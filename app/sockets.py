from flask_socketio import join_room, leave_room, emit
from flask import session
from .state import active_rooms, active_users
from .models.models import Message
from .services.personality import personality_to_behavior, generate_name_and_summary, default_personality
from .routes.experiment import get_experiment_manager
from .pipelines.web_pipeline import WebPipeline
from .pipelines.control_pipeline import ControlPipeline
from .utils.room_utils import create_room_dict
import logging
import time

logger = logging.getLogger(__name__)

def register_socket_handlers(socketio):
    @socketio.on('connect')
    def handle_connect():
        logger.info('Client connected')
        if 'user_email' not in session or 'room_name' not in session:
            emit('message', {
                'user': 'System',
                'text': 'Please join a chat room first.'
            })
            return
        
        user_email = session['user_email']
        room_name = session['room_name']
        nickname = session.get('nickname', 'Unknown User')
        
        # Add user to active_users with nickname
        active_users[user_email] = {
            'name': nickname,  # Store nickname instead of actual name
            'room': room_name
        }
        
        # Get or create room
        if room_name not in active_rooms:
            logger.warning(f"Room {room_name} not found in active_rooms during connect")
            try:
                # Try to restore the room from experiment data
                experiment_manager = get_experiment_manager()
                room_info = experiment_manager.experiment_data['rooms'].get(room_name)
                if room_info:
                    logger.info(f"Found room info in experiment data, restoring room {room_name}")
                    if room_info['condition'] == 'treatment':
                        pipeline = WebPipeline(experiment_manager.config, room_name, room_info['task'], personality=default_personality)
                    else:
                        pipeline = ControlPipeline(experiment_manager.config, room_name, room_info['task'])
                    
                    active_rooms[room_name] = create_room_dict(room_name, pipeline)
                    logger.info(f"Restored room {room_name} from experiment data")
                else:
                    logger.error(f"Room {room_name} not found in experiment data")
                    emit('message', {
                        'user': 'System',
                        'text': 'The chat room no longer exists. Please create or join another room.'
                    })
                    return
            except Exception as e:
                logger.error(f"Error restoring room {room_name}: {str(e)}")
                emit('message', {
                    'user': 'System',
                    'text': 'Error initializing chat room. Please try again.'
                })
                return
        
        # Add user to room
        room = active_rooms[room_name]
        room['participants'].add(user_email)
        
        # Join the socket room
        join_room(room_name)
        logger.info(f"User {nickname} joined room {room_name}")
        
        # Load and send message history from the pipeline's memory manager
        if room['pipeline']:
            try:
                context = room['pipeline'].memory_manager.get_context(room_name)
                for msg in context:
                    if msg['role'] != 'system':  # Skip system messages from context
                        emit('message', {
                            'user': msg.get('name', msg['role']),
                            'text': msg['content'],
                            'from_history': True
                        })
            except Exception as e:
                logger.error(f"Error loading message history: {str(e)}")
        
        # Notify others that user has joined
        join_message = {
            'user': 'System',
            'text': f"{nickname} has joined the chat."
        }
        emit('message', join_message, room=room_name, include_self=False)
        
        # Send current participants list with nicknames
        participant_names = []
        for email in room['participants']:
            if email in active_users:
                participant_names.append(active_users[email]['name'])  # Use nickname
        
        # Add AI to participants list if it's a treatment team
        if session.get('condition') == 'treatment':
            try:
                # Get AI nickname from experiment data
                experiment_manager = get_experiment_manager()
                team_id = session.get('team_id')
                if team_id in experiment_manager.experiment_data['teams']:
                    team_data = experiment_manager.experiment_data['teams'][team_id]
                    if 'nicknames' in team_data and len(team_data['nicknames']) > 0:
                        ai_nickname = team_data['nicknames'][-1]  # AI nickname is the last one in the list
                        participant_names.append(ai_nickname)
            except Exception as e:
                logger.error(f"Error getting AI nickname: {str(e)}")
        
        logger.info(f"Current participants in room {room_name}: {participant_names}")
        emit('update_participants', {
            'participants': participant_names
        }, room=room_name)

    @socketio.on('disconnect')
    def handle_disconnect():
        if 'user_email' in session:
            user_email = session['user_email']
            room_name = session.get('room_name')
            nickname = session.get('nickname', 'Unknown User')
            
            if room_name and room_name in active_rooms:
                room = active_rooms[room_name]
                room['participants'].discard(user_email)
                
                # Remove room if empty
                if not room['participants']:
                    active_rooms.pop(room_name, None)
                else:
                    # Notify others that user has left
                    leave_message = {
                        'user': 'System',
                        'text': f"{nickname} has left the chat."
                    }
                    emit('message', leave_message, room=room_name)
                    
                    # Update participants list for remaining users
                    participant_names = []
                    for email in room['participants']:
                        if email in active_users:
                            participant_names.append(active_users[email]['name'])  # Use nickname
                    
                    # Add AI to participants list if it's a treatment team
                    if session.get('condition') == 'treatment':
                        try:
                            # Get AI nickname from experiment data
                            experiment_manager = get_experiment_manager()
                            team_id = session.get('team_id')
                            if team_id in experiment_manager.experiment_data['teams']:
                                team_data = experiment_manager.experiment_data['teams'][team_id]
                                if 'nicknames' in team_data and len(team_data['nicknames']) > 0:
                                    ai_nickname = team_data['nicknames'][-1]  # AI nickname is the last one in the list
                                    participant_names.append(ai_nickname)
                        except Exception as e:
                            logger.error(f"Error getting AI nickname: {str(e)}")
                    
                    logger.info(f"Updated participants after disconnect: {participant_names}")
                    emit('update_participants', {
                        'participants': participant_names
                    }, room=room_name)
                
                leave_room(room_name)
            
            # Remove user from active_users
            active_users.pop(user_email, None)
            logger.info(f"User {nickname} disconnected and removed from active_users")
        
        logger.info('Client disconnected')

    @socketio.on('message')
    def handle_message(data):
        """Process incoming chat messages"""
        try:
            # Extract user email and room name from session
            user_email = session.get('user_email')
            room_name = session.get('room_name')
            
            if not user_email or not room_name:
                emit('error', {'message': 'User not authenticated or room not joined'})
                return
            
            if room_name not in active_rooms:
                emit('error', {'message': 'Room not found'})
                return
                
            room = active_rooms[room_name]
            
            # Get the user nickname
            nickname = session.get('nickname', 'Unknown User')
            
            # Extract message content
            message_content = data.get('text', '')
            
            logger.info(f"Received message from {nickname}: {message_content}")
            
            # If this message is from history, do not process with AI or rebroadcast
            if data.get('from_history'):
                logger.info('Skipping AI response for history message')
                return
            
            # Create message object with nickname instead of email
            message = Message(
                content=message_content,
                user_id=nickname,  # Use nickname instead of email
                channel_name=room_name,
                ts=time.time(),
                type='chat',
                role='user'
            )
            
            # Create user profile dict for the pipeline with nickname
            user_profile_dict = {
                'user_id': nickname,  # Use nickname instead of email
                'name': nickname,     # Use nickname
                'room_id': room_name
            }
            
            # Process message through pipeline first
            if room['pipeline']:
                try:
                    # This will handle saving the message and adding it to memory
                    response = room['pipeline'].process_message(message, user_profile_dict)
                    
                    # If there's a response, broadcast it to the room
                    if response:
                        # Get AI nickname from experiment data
                        ai_nickname = 'AI'  # Default fallback
                        try:
                            experiment_manager = get_experiment_manager()
                            team_id = session.get('team_id')
                            if team_id in experiment_manager.experiment_data['teams']:
                                team_data = experiment_manager.experiment_data['teams'][team_id]
                                if 'nicknames' in team_data and len(team_data['nicknames']) > 0:
                                    ai_nickname = team_data['nicknames'][-1]  # AI nickname is the last one in the list
                        except Exception as e:
                            logger.error(f"Error getting AI nickname: {str(e)}")
                        
                        bot_msg = {
                            'user': ai_nickname,
                            'text': response
                        }
                        emit('message', bot_msg, room=room_name)
                except Exception as e:
                    logger.error(f"Error processing AI response: {str(e)}")
                    emit('error', {'message': 'Error processing AI response'}, room=room_name)
            
            # Broadcast the user message to the room
            emit_msg = {
                'user': nickname,
                'text': message_content
            }
            emit('message', emit_msg, room=room_name)
            
        except Exception as e:
            logger.error(f"Error handling message: {str(e)}")
            emit('error', {'message': 'Error processing message'}, room=room_name)

    @socketio.on('update_personality')
    def handle_personality_update(data):
        if 'user_email' not in session or 'room_name' not in session:
            return
        
        user_email = session['user_email']
        room_name = session['room_name']
        room = active_rooms.get(room_name)
        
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
                room['pipeline'].db_manager.save_persona(room_name, personality)
            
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
            emit('personality_updated', response_data, room=room_name)
            
            # Add system message about the update
            update_message = {
                'user': 'System',
                'text': f"{session['name']} has updated the team interaction settings."
            }
            emit('message', update_message, room=room_name)
        except Exception as e:
            logger.error(f"Error updating personality: {str(e)}")
            emit('message', {
                'user': 'System',
                'text': 'Failed to update team interaction settings.'
            })
