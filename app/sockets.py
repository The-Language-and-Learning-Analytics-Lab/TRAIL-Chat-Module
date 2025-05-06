import time
import logging
import re
from app.extensions import db
from flask import Flask, g, request
from flask_socketio import join_room, leave_room, emit, disconnect
import os
from app.authentication.clerk_auth import get_current_user, clerk_required, clerk
from clerk_backend_api import Clerk
from clerk_backend_api.jwks_helpers import authenticate_request, AuthenticateRequestOptions
from app.models.user import User
from app.models.task import Task
from app.models.team_assignment import TeamAssignment
from .state import active_rooms, active_users
from .models.models import Message
from app.pipelines.socket_pipeline import SocketPipeline

logger = logging.getLogger(__name__)

active_sessions = {}    

def register_socket_handlers(socketio: Flask):
    @socketio.on('connect')
    def on_connect(auth):
        """
        Handled after Clerk auth; set up rooms and pipelines.
        """
        token = auth.get("token") if isinstance(auth, dict) else None
        if not token:
            logger.warning("WS connect no token")
            raise ConnectionRefusedError("Missing token")

        request.cookies = request.cookies.copy()
        request.cookies["__session"] = token
        
        try:
            state = clerk.authenticate_request(
                request,
                AuthenticateRequestOptions(authorized_parties=["http://localhost:3000"])
            )
        except Exception:
            return False 

        g.auth_state = state

        try:
            get_current_user()
        except Exception as e:
            logger.info(f"WS connect no user: {e}")
            return False

        db_user = get_current_user()
        sid = request.sid
        active_sessions[sid] = db_user.id

        room_code = request.args.get('room_id')
        if not room_code:
            emit('error', {'message': 'No room specified.'})
            return False
        
        m = re.match(r"^task(?P<tid>\d+)_team(?P<tno>\d+)$", room_code or "")
        if not m:
            emit('task_information', {'error': 'Invalid room code.'}, room=request.sid)
            return False

        task_id    = int(m.group('tid'))
        team_number= int(m.group('tno'))

        # load your Task
        task = Task.query.get(task_id)
        if not task:
            emit('task_information', {'error': 'Task not found.'}, room=request.sid)
            return False
        
        assign = TeamAssignment.get_team_for_participant(db.session, db_user, task)
        if not assign:
            emit('task_information', {'error': 'You have no team assignment for this task.'}, room=request.sid)
            return False
        
        members = (
        db.session.query(TeamAssignment)
            .filter_by(task_id=task_id, team_number=team_number)
            .join(TeamAssignment.participant)
            .all()
        )
        member_usernames = [a.participant.username for a in members]

        active_users[db_user.id] = {'name': db_user.username, 'room_id': room_code}
        room = active_rooms.setdefault(room_code, {
            'participants': set(),
            'messages': [],
            'pipeline': None
        })
        room['participants'].add(db_user.id)

        if room['pipeline'] is None:
            try:
                room['pipeline'] = SocketPipeline(room_code)
                logger.info(f"Pipeline created for room {room_code}")
            except Exception:
                logger.exception("Failed to create pipeline")
                emit('error', {'message': 'Server configuration error.'})
                return False

        join_room(room_code)

        sys_msg = {'user': 'System', 'text': f"{db_user.username} joined."}
        emit('message', sys_msg, room=room_code, include_self=False)
        room['messages'].append(sys_msg)

        emit('update_participants', {
            'participants': [active_users[uid]['name'] for uid in room['participants']]
        }, room=room_code)

        payload = {
        'task': {
            'id':                task.id,
            'task_name':         task.task_name,
            'task_description':  task.task_description,
            'time_limit':        task.time_limit,
            'status':            task.status,
            'start_time':        task.start_time.isoformat() if task.start_time else None,
            'end_time':          task.end_time.isoformat()   if task.end_time   else None,
        },
        'team': {
            'team_number':     assign['team_number'],
            'team_start_time': assign['team_start_time'].isoformat() if assign['team_start_time'] else None,
            'team_end_time':   assign['team_end_time'].isoformat()   if assign['team_end_time']   else None,
            'members':         member_usernames
        }
        }

        emit('task_information', payload, room=request.sid)

        return True

    @socketio.on('disconnect')
    def on_disconnect():
        sid = request.sid
        user_id = active_sessions.pop(sid, None)
        if not user_id:
            return

        info = active_users.pop(user_id, None)
        if not info:
            return

        room_code = info['room_id']
        room = active_rooms.get(room_code)
        if room:
            room['participants'].discard(user_id)
            leave_room(room_code)

            leave_msg = {'user': 'System', 'text': f"{info['name']} left."}
            emit('message', leave_msg, room=room_code)
            room['messages'].append(leave_msg)
            emit('update_participants', {
                'participants': [active_users[uid]['name'] for uid in room['participants']]
            }, room=room_code)

            if not room['participants']:
                active_rooms.pop(room_code, None)

        logger.info(f"{info['name']} disconnected from {room_code}")

    @socketio.on('message')
    def on_message(data):
        """
        Handle incoming chat messages from authenticated users.
        """
        logger.info(f"Received message: {data}")
        sid = request.sid
        if sid not in active_sessions:
            logger.warning("Message from unauthenticated user")
            return disconnect()
        
        db_user = User.query.filter_by(id=active_sessions[sid]).first()

        if not db_user:
            logger.warning("Message from unauthenticated user")
            return disconnect()

        room_code = active_users.get(db_user.id, {}).get('room_id')
        if not room_code or room_code not in active_rooms:
            return emit('error', {'message': 'Invalid room.'})

        text = (data.get('text') or "").strip()
        if not text:
            return

        emit('message', {'user': db_user.username, 'text': text}, room=room_code)
        active_rooms[room_code]['messages'].append({'user': db_user.username, 'text': text})

        msg = Message(
            content=text,
            user_id=db_user.id,
            channel_name=room_code,
            ts=time.time(),
            role='user',
            type='chat'
        )

        try:
            pipeline: SocketPipeline = active_rooms[room_code]['pipeline']
            reply = pipeline.process_message(msg, {
                'user_id': db_user.id,
                'name': db_user.username,
                'room_id': room_code
            })
            if reply:
                emit('message', {'user': 'AI', 'text': reply}, room=room_code)
                active_rooms[room_code]['messages'].append({'user': 'AI', 'text': reply})
        except Exception:
            logger.exception("Error in pipeline.process_message")
            emit('message', {'user': 'AI', 'text': "Sorry, something went wrong."}, room=room_code)
