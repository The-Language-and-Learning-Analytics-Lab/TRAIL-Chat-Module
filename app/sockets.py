import time
import logging
from flask import request, Flask, g
from flask_socketio import join_room, leave_room, emit, disconnect
import os
from app.authentication.clerk_auth import get_current_user, clerk_required, clerk
from clerk_backend_api import Clerk
from clerk_backend_api.jwks_helpers import authenticate_request, AuthenticateRequestOptions
from app.models.user import User
from .state import active_rooms, active_users
from .models.models import Message
from app.pipelines.socket_pipeline import SocketPipeline

logger = logging.getLogger(__name__)

# Map socket sid -> user_id
active_sessions = {}    # { sid: user_id }

def register_socket_handlers(socketio: Flask):
    @socketio.on('connect')
    def on_connect(auth):
        """
        Handled after Clerk auth; set up rooms and pipelines.
        """
        token = auth.get("token") if isinstance(auth, dict) else None
        if not token:
            logger.warning("WS connect no token")
            # returning False or raising ConnectionRefusedError both work
            raise ConnectionRefusedError("Missing token")

        # Inject the token into a fake cookie header so authenticate_request still works
        request.cookies = request.cookies.copy()
        request.cookies["__session"] = token
        
        try:
            state = clerk.authenticate_request(
                request,
                AuthenticateRequestOptions(authorized_parties=["http://localhost:3000"])
            )
        except Exception:
            return False  # reject the handshake

        # 2) stash it on `g` for later
        g.auth_state = state

        # 3) call our helper once to load & cache the User
        try:
            get_current_user()
        except Exception as e:
            logger.info(f"WS connect no user: {e}")
            return False  # reject if 401/404

        db_user = get_current_user()
        sid = request.sid
        active_sessions[sid] = db_user.id

        room_code = request.args.get('room_id')
        if not room_code:
            emit('error', {'message': 'No room specified.'})
            return False

        # Track user → room
        active_users[db_user.id] = {'name': db_user.username, 'room_id': room_code}
        room = active_rooms.setdefault(room_code, {
            'participants': set(),
            'messages': [],
            'pipeline': None
        })
        room['participants'].add(db_user.id)

        # Create pipeline on first join
        if room['pipeline'] is None:
            try:
                room['pipeline'] = SocketPipeline(room_code)
                logger.info(f"Pipeline created for room {room_code}")
            except Exception:
                logger.exception("Failed to create pipeline")
                emit('error', {'message': 'Server configuration error.'})
                return False

        join_room(room_code)

        # Broadcast system join message
        sys_msg = {'user': 'System', 'text': f"{db_user.username} joined."}
        emit('message', sys_msg, room=room_code, include_self=False)
        room['messages'].append(sys_msg)

        # Update participants list
        emit('update_participants', {
            'participants': [active_users[uid]['name'] for uid in room['participants']]
        }, room=room_code)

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
    @clerk_required
    def on_message(data):
        """
        Handle incoming chat messages from authenticated users.
        """
        db_user = get_current_user()
        sid = request.sid
        # Ensure mapping
        if sid not in active_sessions:
            return disconnect()

        room_code = active_users.get(db_user.id, {}).get('room_id')
        if not room_code or room_code not in active_rooms:
            return emit('error', {'message': 'Invalid room.'})

        text = (data.get('text') or "").strip()
        if not text:
            return

        # Broadcast the user's message
        emit('message', {'user': db_user.username, 'text': text}, room=room_code)
        active_rooms[room_code]['messages'].append({'user': db_user.username, 'text': text})

        # Optionally persist
        msg = Message(
            content=text,
            user_id=db_user.id,
            channel_name=room_code,
            ts=time.time(),
            role='user',
            type='chat'
        )
        # db.session.add(msg); db.session.commit()

        # Run pipeline & broadcast AI reply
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
