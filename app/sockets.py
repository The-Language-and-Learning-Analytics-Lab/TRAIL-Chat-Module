from flask_socketio import join_room, leave_room, emit
from flask import session, request, current_app
from .state import active_rooms, active_users
from .models.models import Message
from .services.personality import personality_to_behavior, generate_name_and_summary
import logging
import time

logger = logging.getLogger(__name__)

def register_socket_handlers(socketio):
    @socketio.on('connect')
    def handle_connect():
        logger.info('Client connected')

        if 'user_id' not in session or 'room_id' not in session:
            logger.warning('FROM on(connect) -> user_id or room_id not in session')
            emit('message', {
                'user': 'System',
                'text': 'Please join a chat room first.'
            })
            return
        
        user_id = session['user_id']
        user_info = active_users.get(user_id)
        
        if not user_info:
            logger.warning(f"User {user_id} not found in active_users during connect")
            emit('message', {
                'user': 'System',
                'text': 'Your session has expired. Please rejoin the chat room.'
            })
            return
        
        room_id = user_info['room_id']
        room = active_rooms.get(room_id)
        
        if not room:
            logger.warning(f"Room {room_id} not found in active_rooms during connect")
            emit('message', {
                'user': 'System',
                'text': 'The chat room no longer exists. Please create or join another room.'
            })
            return
        
        join_room(room_id)
        
        # Send chat history to the new user
        # for message in room['messages']:
        #     # Only send valid messages
        #     if 'user' in message and message['user'] and 'text' in message and message['text']:
        #         emit('message', message)
                
        # Notify others that user has joined
        join_message = {
            'user': 'System',
            'text': f"{user_info['name']} has joined the chat."
        }
        emit('message', join_message, room=room_id, include_self=False)
        room['messages'].append(join_message)
        # Send current participants list
        participant_names = []
        for uid in room['participants']:
            if uid in active_users:
                participant_names.append(active_users[uid]['name'])
        
        emit('update_participants', {
            'participants': participant_names
        }, room=room_id)


    @socketio.on('disconnect')
    def handle_disconnect():
        if 'user_id' in session:
            user_id = session['user_id']
            user_info = active_users.get(user_id)
            
            if user_info:
                room_id = user_info['room_id']
                room = active_rooms.get(room_id)
                
                if room:
                    room['participants'].discard(user_id)
                    
                    # Remove room if empty
                    if not room['participants']:
                        active_rooms.pop(room_id, None)
                    else:
                        # Notify others that user has left
                        leave_message = {
                            'user': 'System',
                            'text': f"{user_info['name']} has left the chat."
                        }
                        emit('message', leave_message, room=room_id)
                        room['messages'].append(leave_message)
                        
                        # Update participants list for remaining users
                        participant_names = []
                        for uid in room['participants']:
                            if uid in active_users:
                                participant_names.append(active_users[uid]['name'])
                        
                        emit('update_participants', {
                            'participants': participant_names
                        }, room=room_id)
                    
                    leave_room(room_id)
                
                active_users.pop(user_id, None)
        
        logger.info('Client disconnected')

    @socketio.on('message')
    def handle_message(data):
        """Process incoming chat messages"""
        try:
            # Extract user ID and room ID from session
            user_id = session.get('user_id')
            room_id = session.get('room_id')
            
            if not user_id or not room_id:
                emit('error', {'message': 'User not authenticated or room not joined'})
                logger.info('User not authenticated or room not joined')
                return
            
            if room_id not in active_rooms:
                emit('error', {'message': 'Room not found'})
                logger.info('Room not found')
                return
                
            room = active_rooms[room_id]
            
            # Get the user name
            user_name = active_users[user_id]['name'] if user_id in active_users else 'Unknown User'
            
            # Extract message content directly from data 
            # The client sends text directly in the data object, not nested in content
            message_content = data.get('text', '')
            
            logger.info(f"Received message from {user_name}: {message_content}")
            
            # Create message object with channel_name instead of room_id
            message = Message(
                content=message_content,
                user_id=user_id,
                channel_name=room_id,  # Use channel_name instead of room_id
                ts=time.time(),  # Use ts instead of timestamp
                type='chat',
                role='user'  # Add required role parameter
            )
            
            # Save message to database using the room's pipeline db_manager
            # if room['pipeline'] and room['pipeline'].db_manager:
            #     room['pipeline'].db_manager.save_message(message)
            
            # Broadcast the message to the room
            emit_msg = {
                'user': user_name,
                'text': message_content
            }
            emit('message', emit_msg, room=room_id)
            
            # Store message in room history
            room['messages'].append(emit_msg)
            
            # Create user profile dict for the pipeline
            user_profile_dict = {
                'user_id': user_id,
                'name': user_name,
                'room_id': room_id
            }
            
            # Check if we should generate a response
            # Use the pipeline to process the message with the user profile
            if room['pipeline']:
                response = room['pipeline'].process_message(message, user_profile_dict)
                
                # If there's a response, broadcast it to the room
                if response:
                    bot_msg = {
                        'user': 'AI',
                        'text': response
                    }
                    emit('message', bot_msg, room=room_id)
                    room['messages'].append(bot_msg)
                
        except Exception as e:
            logger.exception(f"Error handling message: {e}")

    @socketio.on('update_personality')
    def handle_personality_update(data):
        if 'user_id' not in session or 'room_id' not in session:
            return
        
        user_id = session['user_id']
        room_id = session['room_id']
        room = active_rooms.get(room_id)
        
        if not room:
            return
        
        try:
            # Update personality traits
            personality = room['pipeline'].personality
            traits_updated = False
            
            # Check if traits were provided and update them
            if 'traits' in data:
                # Update traits with subcomponents
                for trait, subcomponents in data['traits'].items():
                    if trait in personality.traits:
                        # For each subcomponent of the trait
                        for subcomponent, level in subcomponents.items():
                            # Update the level for this subcomponent
                            if personality.traits[trait].get(subcomponent) != level:
                                traits_updated = True
                            personality.traits[trait][subcomponent] = level
            
            # If traits were updated, regenerate name and description
            if traits_updated:
                # Get behavior map
                behavior_map = personality_to_behavior(personality.traits)
                
                try:
                    # Generate new name and description based on the traits
                    name_desc = generate_name_and_summary(personality.traits, behavior_map)
                    personality.name = name_desc.get("name", personality.name)
                    personality.description = name_desc.get("summary", personality.description)
                    logger.info(f"Generated new name: {personality.name} and description for personality")
                except Exception as e:
                    # If generation fails, keep existing name and description
                    logger.error(f"Error generating name and description: {str(e)}")
                    # Use manually provided name and description as fallback
                    if 'name' in data:
                        personality.name = data['name']
                    if 'description' in data:
                        personality.description = data['description']
            else:
                # If traits weren't updated, use the provided name and description
                if 'name' in data:
                    personality.name = data['name']
                if 'description' in data:
                    personality.description = data['description']
            
            # Update response characteristics
            if 'response_characteristics' in data:
                # Update response characteristics dictionary
                for characteristic, value in data['response_characteristics'].items():
                    personality.response_characteristics[characteristic] = value
            
            # Update communication style if provided
            if 'communication_style' in data:
                personality.communication_style = data['communication_style']
            
            # Save updated personality to database
            if room['pipeline'].db_manager:
                room['pipeline'].db_manager.save_persona(room_id, personality)
            
            # Get updated behavior map for response
            behavior_map = personality_to_behavior(personality.traits)
            
            # Notify all users in the room about the personality update
            response_data = {
                'name': personality.name,
                'description': personality.description,
                'traits': personality.traits,
                'response_characteristics': personality.response_characteristics,
                'behavior_map': behavior_map
            }
            
            logger.info(f"Emitting personality_updated event with name: {personality.name}, description: {personality.description}")
            emit('personality_updated', response_data, room=room_id)
            
            # Add system message about the update
            update_message = {
                'user': 'System',
                'text': f"{session['name']} has updated the team interaction settings."
            }
            emit('message', update_message, room=room_id)
            room['messages'].append(update_message)
            
        except Exception as e:
            logger.error(f"Error updating personality: {str(e)}")
            emit('message', {
                'user': 'System',
                'text': 'Failed to update team interaction settings.'
            })
