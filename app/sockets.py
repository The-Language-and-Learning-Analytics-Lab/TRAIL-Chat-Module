from flask_socketio import join_room, leave_room, emit
from flask import request, g
from .state import active_rooms, active_users
from .models.models import Message
from .services.personality import personality_to_behavior, generate_name_and_summary
from app.authentication.clerk_auth import authenticate_request, get_current_user
import logging
import time

logger = logging.getLogger(__name__)

def register_socket_handlers(socketio):
    @socketio.on('connect')
    def handle_connect():
        logger.info('Client connected')

        # Authenticate with Clerk using the request header
        if not authenticate_request():
            emit('message', {
                'user': 'System',
                'text': 'Authentication failed. Please sign in again.'
            })
            return

        user = get_current_user()
        if not user:
            emit('message', {
                'user': 'System',
                'text': 'User not found in database.'
            })
            return

        room_id = request.args.get('room_id')
        if not room_id:
            emit('message', {
                'user': 'System',
                'text': 'No room specified. Please join a room.'
            })
            return

        # Register in active_users and active_rooms
        user_id = user.id
        active_users[user_id] = {
            'name': user.username,
            'room_id': room_id
        }

        room = active_rooms.setdefault(room_id, {
            'participants': set(),
            'messages': [],
            'pipeline': None
        })
        room['participants'].add(user_id)

        join_room(room_id)

        join_message = {
            'user': 'System',
            'text': f"{user.username} has joined the chat."
        }
        emit('message', join_message, room=room_id, include_self=False)
        room['messages'].append(join_message)

        emit('update_participants', {
            'participants': [active_users[uid]['name'] for uid in room['participants'] if uid in active_users]
        }, room=room_id)

    @socketio.on('disconnect')
    def handle_disconnect():
        user = get_current_user()
        if not user:
            logger.warning('No user found on disconnect')
            return

        user_id = user.id
        user_info = active_users.pop(user_id, None)

        if user_info:
            room_id = user_info['room_id']
            room = active_rooms.get(room_id)
            if room:
                room['participants'].discard(user_id)

                if not room['participants']:
                    active_rooms.pop(room_id, None)
                else:
                    leave_message = {
                        'user': 'System',
                        'text': f"{user.username} has left the chat."
                    }
                    emit('message', leave_message, room=room_id)
                    room['messages'].append(leave_message)

                    emit('update_participants', {
                        'participants': [active_users[uid]['name'] for uid in room['participants'] if uid in active_users]
                    }, room=room_id)

                leave_room(room_id)

        logger.info(f"{user.username} disconnected")

    @socketio.on('message')
    def handle_message(data):
        if not authenticate_request():
            emit('error', {'message': 'Authentication failed'})
            return

        user = get_current_user()
        if not user:
            emit('error', {'message': 'User not found'})
            return

        user_id = user.id
        room_id = active_users.get(user_id, {}).get('room_id')

        if not room_id or room_id not in active_rooms:
            emit('error', {'message': 'Invalid or missing room'})
            return

        room = active_rooms[room_id]
        message_content = data.get('text', '')

        logger.info(f"{user.username}: {message_content}")

        message = Message(
            content=message_content,
            user_id=user_id,
            channel_name=room_id,
            ts=time.time(),
            type='chat',
            role='user'
        )

        # if room['pipeline'] and room['pipeline'].db_manager:
        #     room['pipeline'].db_manager.save_message(message)

        emit_msg = {
            'user': user.username,
            'text': message_content
        }
        emit('message', emit_msg, room=room_id)
        room['messages'].append(emit_msg)

        if room['pipeline']:
            user_profile_dict = {
                'user_id': user_id,
                'name': user.username,
                'room_id': room_id
            }

            response = room['pipeline'].process_message(message, user_profile_dict)
            if response:
                bot_msg = {
                    'user': 'AI',
                    'text': response
                }
                emit('message', bot_msg, room=room_id)
                room['messages'].append(bot_msg)

    @socketio.on('update_personality')
    def handle_personality_update(data):
        if not authenticate_request():
            return

        user = get_current_user()
        if not user:
            return

        user_id = user.id
        room_id = active_users.get(user_id, {}).get('room_id')
        room = active_rooms.get(room_id)

        if not room or not room['pipeline']:
            return

        try:
            personality = room['pipeline'].personality
            traits_updated = False

            if 'traits' in data:
                for trait, subcomponents in data['traits'].items():
                    if trait in personality.traits:
                        for sub, level in subcomponents.items():
                            if personality.traits[trait].get(sub) != level:
                                traits_updated = True
                            personality.traits[trait][sub] = level

            if traits_updated:
                behavior_map = personality_to_behavior(personality.traits)
                name_desc = generate_name_and_summary(personality.traits, behavior_map)
                personality.name = name_desc.get("name", personality.name)
                personality.description = name_desc.get("summary", personality.description)
            else:
                personality.name = data.get('name', personality.name)
                personality.description = data.get('description', personality.description)

            if 'response_characteristics' in data:
                personality.response_characteristics.update(data['response_characteristics'])

            if 'communication_style' in data:
                personality.communication_style = data['communication_style']

            if room['pipeline'].db_manager:
                room['pipeline'].db_manager.save_persona(room_id, personality)

            emit('personality_updated', {
                'name': personality.name,
                'description': personality.description,
                'traits': personality.traits,
                'response_characteristics': personality.response_characteristics,
                'behavior_map': personality_to_behavior(personality.traits)
            }, room=room_id)

            update_message = {
                'user': 'System',
                'text': f"{user.username} has updated the team interaction settings."
            }
            emit('message', update_message, room=room_id)
            room['messages'].append(update_message)

        except Exception as e:
            logger.error(f"Personality update failed: {e}")
            emit('message', {
                'user': 'System',
                'text': 'Failed to update personality settings.'
            })
