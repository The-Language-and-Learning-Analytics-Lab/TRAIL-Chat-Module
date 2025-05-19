from flask_socketio import join_room, leave_room, emit, disconnect
from flask import session, request
from .state import active_rooms, active_users
from .models.models import Message
from .services.personality import personality_to_behavior, generate_name_and_summary, default_personality
from .routes.experiment import get_experiment_manager
from .pipelines.web_pipeline import WebPipeline
from .pipelines.control_pipeline import ControlPipeline
from .utils.room_utils import create_room_dict
import logging
import time
import json

logger = logging.getLogger(__name__)

def register_socket_handlers(socketio):
    # Track user connections to handle multiple tabs/windows
    user_connections = {}

    @socketio.on('join')
    def handle_join(data):
        """Handle explicit room join requests"""
        try:
            user_email = session.get('user_email')
            room_name = data.get('room_name')
            nickname = session.get('nickname', 'Unknown User')

            if not user_email or not room_name:
                emit('error', {'message': 'Missing user email or room name'})
                return

            # Verify room authorization
            if session.get('room_name') != room_name:
                emit('error', {'message': 'Not authorized to join this room'})
                return

            # Get room info from experiment manager
            experiment_manager = get_experiment_manager()
            room_info = experiment_manager.experiment_data['rooms'].get(room_name)
            if not room_info:
                emit('error', {'message': 'Room not found'})
                return

            # Join the socket room
            join_room(room_name)
            logger.info(f"User {nickname} ({user_email}) joining room {room_name}")

            # Update session
            session['room_name'] = room_name

            # Initialize or update user connections tracking
            if user_email not in user_connections:
                user_connections[user_email] = set()
            user_connections[user_email].add(request.sid)

            # Add user to active_users if not already present
            if user_email not in active_users:
                active_users[user_email] = {
                    'name': nickname,
                    'room': room_name,
                    'connection_count': 1
                }
            else:
                active_users[user_email]['connection_count'] = len(user_connections[user_email])

            # Get or create room
            if room_name not in active_rooms:
                try:
                    # Try to restore the room from experiment data
                    if room_info:
                        logger.info(f"Found room info in experiment data, restoring room {room_name}")
                        if room_info['condition'] == 'treatment':
                            pipeline = WebPipeline(experiment_manager.config, room_name, room_info['task'], personality=default_personality)
                        else:
                            pipeline = ControlPipeline(experiment_manager.config, room_name, room_info['task'])
                        
                        active_rooms[room_name] = create_room_dict(room_name, pipeline)
                        logger.info(f"Restored room {room_name} from experiment data")
                    else:
                        emit('error', {'message': 'Room not found'})
                        return
                except Exception as e:
                    logger.error(f"Error restoring room {room_name}: {str(e)}")
                    emit('error', {'message': 'Error initializing chat room'})
                    return

            # Add user to room participants
            room = active_rooms[room_name]
            if user_email not in room['participants']:
                room['participants'].add(user_email)
                # Notify others that user has joined
                join_message = {
                    'user': 'System',
                    'user_id': 'system',
                    'text': f"{nickname} has joined the chat.",
                    'timestamp': time.time(),
                    'message_id': f"system:join:{time.time()}"
                }
                emit('message', join_message, room=room_name, include_self=False)

            # Load and send message history
            try:
                all_messages = []
                message_ids = set()  # Track unique message IDs
                
                # Get messages from database manager
                if room['pipeline'] and hasattr(room['pipeline'].db_manager, 'get_messages'):
                    try:
                        db_messages = room['pipeline'].db_manager.get_messages(room_name)
                        for msg in db_messages:
                            msg_id = f"{msg.user_id}:{msg.content}:{msg.ts}"
                            if msg_id not in message_ids:
                                # Get nickname for the user
                                nickname = room['pipeline'].db_manager.get_user_nickname(msg.user_id)
                                if not nickname:
                                    nickname = msg.user_id
                                message_ids.add(msg_id)
                                all_messages.append({
                                    'user': nickname,  # Use nickname for display
                                    'user_id': msg.user_id,  # Keep original user_id
                                    'text': msg.content,
                                    'timestamp': msg.ts,
                                    'message_id': msg_id,
                                    'nickname': nickname  # Explicitly include nickname
                                })
                    except Exception as e:
                        logger.error(f"Error loading message history: {str(e)}")
                        emit('error', {'message': 'Error loading message history'})

                # Sort messages by timestamp
                all_messages.sort(key=lambda x: x['timestamp'])

                # Send messages to client
                for message in all_messages:
                    emit('message', message)

                logger.info(f"Sent {len(all_messages)} messages from history to user {nickname}")

            except Exception as e:
                logger.error(f"Error loading message history: {str(e)}")
                emit('error', {'message': 'Error loading message history'})

            # Update participants list
            update_participants_list(room_name)

        except Exception as e:
            logger.error(f"Error in handle_join: {str(e)}")
            emit('error', {'message': 'Error joining room'})

    @socketio.on('connect')
    def handle_connect():
        """Handle socket connection"""
        logger.info('Client attempting to connect')
        
        # Get session data from auth if session is not available
        auth = request.args.get('auth', {})
        if isinstance(auth, str):
            try:
                auth = json.loads(auth)
            except:
                auth = {}
        
        # Check authentication
        if not session.get('user_email') and not auth.get('sessionId'):
            logger.warning('No session data found, disconnecting client')
            emit('error', {'message': 'Authentication failed'})
            disconnect()
            return

        # If session is empty but we have auth data, try to restore session
        if not session.get('user_email') and auth.get('sessionId'):
            # Here you would implement session restoration logic
            pass

        logger.info('Client connected successfully')

    @socketio.on('disconnect')
    def handle_disconnect():
        """Handle socket disconnection"""
        try:
            user_email = session.get('user_email')
            room_name = session.get('room_name')
            nickname = session.get('nickname', 'Unknown User')

            if not user_email:
                return

            # Update connection tracking
            if user_email in user_connections:
                user_connections[user_email].discard(request.sid)
                remaining_connections = len(user_connections[user_email])

                if remaining_connections == 0:
                    # Only remove from user_connections if no connections remain
                    user_connections.pop(user_email)
                    
                    # Update active_users
                    if user_email in active_users:
                        active_users.pop(user_email)

                    # Handle room cleanup
                    if room_name and room_name in active_rooms:
                        room = active_rooms[room_name]
                        room['participants'].discard(user_email)

                        # Only remove room if explicitly marked for deletion
                        # This prevents accidental room removal due to temporary disconnections
                        if not room['participants'] and room.get('marked_for_deletion', False):
                            active_rooms.pop(room_name, None)
                            logger.info(f"Room {room_name} removed as it was marked for deletion and is empty")
                        else:
                            # Notify others that user has left
                            leave_message = {
                                'user': 'System',
                                'text': f"{nickname} has left the chat."
                            }
                            emit('message', leave_message, room=room_name)
                            
                            # Update participants list
                            update_participants_list(room_name)

                        leave_room(room_name)
                else:
                    # Update connection count in active_users
                    if user_email in active_users:
                        active_users[user_email]['connection_count'] = remaining_connections

            logger.info(f"Client disconnected. User: {nickname}, Remaining connections: {remaining_connections if 'remaining_connections' in locals() else 0}")

        except Exception as e:
            logger.error(f"Error in handle_disconnect: {str(e)}")

    def update_participants_list(room_name):
        """Helper function to update participants list for a room"""
        if room_name not in active_rooms:
            return

        room = active_rooms[room_name]
        participant_names = []
        
        for email in room['participants']:
            if email in active_users:
                participant_names.append(active_users[email]['name'])

        # Add AI to participants list if it's a treatment team
        if session.get('condition') == 'treatment':
            try:
                experiment_manager = get_experiment_manager()
                team_id = session.get('team_id')
                if team_id in experiment_manager.experiment_data['teams']:
                    team_data = experiment_manager.experiment_data['teams'][team_id]
                    if 'nicknames' in team_data and len(team_data['nicknames']) > 0:
                        ai_nickname = team_data['nicknames'][-1]
                        participant_names.append(ai_nickname)
            except Exception as e:
                logger.error(f"Error getting AI nickname: {str(e)}")

        emit('update_participants', {
            'participants': participant_names
        }, room=room_name)

    @socketio.on('message')
    def handle_message(data):
        """Process incoming chat messages"""
        try:
            # Extract user email and room name from session
            user_email = session.get('user_email')
            room_name = session.get('room_name')
            nickname = session.get('nickname', 'Unknown User')
            
            if not user_email or not room_name:
                emit('error', {'message': 'User not authenticated or room not joined'})
                return
            
            if room_name not in active_rooms:
                emit('error', {'message': 'Room not found'})
                return
                
            room = active_rooms[room_name]
            
            # Extract message content
            message_content = data.get('text', '')
            timestamp = data.get('timestamp', time.time())
            
            logger.info(f"Received message from {nickname} ({user_email}): {message_content}")
            
            # Create message object with user_email for identification
            message = Message(
                content=message_content,
                user_id=user_email,  # Use email for identification
                channel_name=room_name,
                ts=timestamp,
                type='chat',
                role='user'
            )
            
            # Create user profile dict for the pipeline with both email and nickname
            user_profile_dict = {
                'user_id': user_email,  # Use email for identification
                'name': nickname,     # Keep nickname for display
                'room_id': room_name
            }
            
            # Broadcast the user message to all clients in the room except sender
            emit_msg = {
                'user': nickname,  # Use nickname for display
                'user_id': user_email,  # Include email for identification
                'text': message_content,
                'timestamp': timestamp,
                'message_id': f"{user_email}:{message_content}:{timestamp}",  # Consistent message ID format
                'nickname': nickname  # Explicitly include nickname
            }
            emit('message', emit_msg, room=room_name, include_self=False)  # Don't include sender
            
            # Process message through pipeline for AI response if appropriate
            if room['pipeline']:
                try:
                    # Get room condition from experiment data
                    experiment_manager = get_experiment_manager()
                    room_info = experiment_manager.experiment_data['rooms'].get(room_name)
                    
                    # Process message through pipeline for both conditions
                    response = room['pipeline'].process_message(message, user_profile_dict)
                    
                    # Only handle AI responses for treatment condition
                    if room_info and room_info['condition'] == 'treatment' and response:
                        # Get AI nickname from database
                        ai_nickname = room['pipeline'].db_manager.get_user_nickname('assistant')
                        if not ai_nickname:
                            # Fallback to experiment data if not in database
                            try:
                                team_id = session.get('team_id')
                                if team_id in experiment_manager.experiment_data['teams']:
                                    team_data = experiment_manager.experiment_data['teams'][team_id]
                                    if 'nicknames' in team_data and len(team_data['nicknames']) > 0:
                                        ai_nickname = team_data['nicknames'][-1]  # AI nickname is the last one in the list
                            except Exception as e:
                                logger.error(f"Error getting AI nickname: {str(e)}")
                                ai_nickname = 'AI'  # Default fallback
                        
                        # Broadcast AI message to room
                        ai_timestamp = time.time()
                        emit('message', {
                            'user': ai_nickname,  # Use AI nickname for display
                            'user_id': 'assistant',  # Keep consistent ID
                            'text': response,
                            'timestamp': ai_timestamp,
                            'message_id': f"assistant:{response}:{ai_timestamp}",
                            'nickname': ai_nickname  # Explicitly include nickname
                        }, room=room_name)
                except Exception as e:
                    logger.error(f"Error processing message through pipeline: {str(e)}")
                    emit('error', {'message': 'Error processing message'}, room=room_name)
            
        except Exception as e:
            logger.error(f"Error in handle_message: {str(e)}")
            emit('error', {'message': 'Error processing message'})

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

    @socketio.on('timer_end')
    def handle_timer_end(data):
        """Handle experiment timer end"""
        try:
            room_name = data.get('room_name')
            end_time = data.get('end_time')
            
            if not room_name or room_name not in active_rooms:
                return
            
            # Get experiment manager
            experiment_manager = get_experiment_manager()
            room_info = experiment_manager.experiment_data['rooms'].get(room_name)
            
            if not room_info:
                return
            
            # Mark room as completed but don't delete it
            room_info['completed'] = True
            room_info['end_time'] = end_time
            
            # Get the appropriate survey URL based on condition
            condition = room_info.get('condition', 'control')
            answer_sheet_url = experiment_manager.experiment_data.get('answer_sheet_url', '')
            survey_url = experiment_manager.experiment_data.get(
                'treatment_survey_url' if condition == 'treatment' else 'control_survey_url',
                ''
            )
            
            # Notify all clients in the room
            emit('timer_ended', {
                'room_name': room_name,
                'end_time': end_time,
                'answer_sheet_url': answer_sheet_url,
                'survey_url': survey_url
            }, room=room_name)
            
            # Add system message about experiment completion with links
            message_text = (
                'The experiment time has ended. Thank you for your participation!\n\n'
                f'Please submit your answers here: {answer_sheet_url}\n'
                f'After submitting your answers, please complete this short survey: {survey_url}'
            )
            
            emit('message', {
                'user': 'System',
                'user_id': 'system',
                'text': message_text,
                'timestamp': time.time()
            }, room=room_name)
            
        except Exception as e:
            logger.error(f"Error handling timer end: {str(e)}")
