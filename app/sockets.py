from flask_socketio import join_room, leave_room, emit, disconnect
from flask import session, request
from .state import active_rooms, active_users
from .models.models import Message
from .services.personality import personality_to_behavior, generate_name_and_summary, default_personality
from .routes.experiment import get_experiment_manager
from .pipelines.web_pipeline import WebPipeline
from .pipelines.control_pipeline import ControlPipeline
from .utils.room_utils import create_room_dict
from .utils.user_cache import update_user_info, get_user_info, set_ai_nickname, get_ai_nickname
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
            condition = session.get('condition')
            
            if not user_email or not room_name:
                emit('error', {'message': 'Missing user email or room name'})
                return

            # Verify room authorization using the original session data
            if session.get('room_name') != room_name:
                emit('error', {'message': 'Not authorized to join this room'})
                return

            # Store connection-specific data
            connection_data = {
                'sid': request.sid,
                'user_email': user_email,
                'nickname': nickname,
                'room_name': room_name,
                'condition': condition
            }
            
            # Track this specific connection
            if user_email not in user_connections:
                user_connections[user_email] = {}
            user_connections[user_email][request.sid] = connection_data

            # Join the socket room
            join_room(room_name)
            logger.info(f"User {nickname} ({user_email}) joining room {room_name} with SID {request.sid}")

            # Get room info from experiment manager
            experiment_manager = get_experiment_manager()
            room_info = experiment_manager.experiment_data['rooms'].get(room_name)
            if not room_info:
                emit('error', {'message': 'Room not found'})
                return

            # Add user to active_users if not already present
            if user_email not in active_users:
                active_users[user_email] = {
                    'name': nickname,
                    'room': room_name,
                    'connection_count': 1,
                    'current_sid': request.sid,
                    'condition': condition
                }
            else:
                active_users[user_email]['connection_count'] = len(user_connections[user_email])
                active_users[user_email]['current_sid'] = request.sid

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
                        
                        # Set AI nickname for treatment rooms
                        if room_info['condition'] == 'treatment':
                            team_id = room_info.get('team_id')
                            if team_id:
                                team_data = experiment_manager.experiment_data['teams'].get(team_id)
                                if team_data and 'nicknames' in team_data and len(team_data['nicknames']) > 0:
                                    ai_nickname = team_data['nicknames'][-1]
                                    set_ai_nickname(active_rooms[room_name], ai_nickname)
                        
                        logger.info(f"Restored room {room_name} from experiment data")
                    else:
                        emit('error', {'message': 'Room not found'})
                        return
                except Exception as e:
                    logger.error(f"Error restoring room {room_name}: {str(e)}")
                    emit('error', {'message': 'Error initializing chat room'})
                    return

            # Add user to room participants and update user info cache
            room = active_rooms[room_name]
            if user_email not in room['participants']:
                room['participants'].add(user_email)
                # Update user info cache
                update_user_info(room, user_email, nickname, user_email)
                # Notify others that user has joined
                join_message = {
                    'user': 'System',
                    'user_id': 'system',
                    'text': f"{nickname} has joined the chat.",
                    'timestamp': time.time(),
                    'message_id': f"system:join:{time.time()}"
                }
                emit('message', join_message, room=room_name, include_self=False)

            # Update participants list immediately after adding the new user
            update_participants_list(room_name)

            # Load and send message history
            try:
                # Get messages from memory manager's queues
                if room['pipeline'] and hasattr(room['pipeline'], 'memory_manager'):
                    memory_manager = room['pipeline'].memory_manager
                    
                    # Initialize queues for this channel if not already done
                    conv_data = memory_manager._get_or_create_channel_queues(room_name)
                    
                    # First ensure all user info is restored
                    experiment_manager = get_experiment_manager()
                    room_info = experiment_manager.experiment_data['rooms'].get(room_name)
                    if room_info:
                        team_id = room_info.get('team_id')
                        if team_id:
                            team_data = experiment_manager.experiment_data['teams'].get(team_id)
                            if team_data and 'nicknames' in team_data:
                                # Restore all user nicknames from team data
                                for i, email in enumerate(team_data.get('members', [])):
                                    if i < len(team_data['nicknames']) - 1:  # -1 because last nickname is for AI
                                        update_user_info(room, email, team_data['nicknames'][i], email)
                                # Restore AI nickname
                                if len(team_data['nicknames']) > 0:
                                    ai_nickname = team_data['nicknames'][-1]
                                    update_user_info(room, 'assistant', ai_nickname, 'assistant')
                    
                    with memory_manager.queue_locks[room_name]:
                        # Convert message queue to message format
                        all_messages = []
                        for msg in list(conv_data["message_queue"]):
                            # Get user info from cache
                            user_info = get_user_info(room, msg['user_id'])
                            # If user info not in cache, try to get from active_users
                            if user_info['nickname'] == msg['user_id'] and msg['user_id'] in active_users:
                                user_info = {
                                    'nickname': active_users[msg['user_id']]['name'],
                                    'email': msg['user_id']
                                }
                                # Update cache for future use
                                update_user_info(room, msg['user_id'], user_info['nickname'], user_info['email'])
                            
                            all_messages.append({
                                'user': user_info['nickname'],
                                'user_id': msg['user_id'],
                                'text': msg['content'],
                                'timestamp': msg['ts'],
                                'message_id': f"{msg['user_id']}:{msg['content']}:{msg['ts']}",
                                'name': user_info['nickname'],
                                'nickname': user_info['nickname']
                            })

                    # Sort messages by timestamp
                    all_messages.sort(key=lambda x: x['timestamp'])

                    # Send messages to client
                    for message in all_messages:
                        emit('message', message)

                    logger.info(f"Sent {len(all_messages)} messages from memory queues to user {nickname}")

            except Exception as e:
                logger.error(f"Error loading message history: {str(e)}")
                emit('error', {'message': 'Error loading message history'})

        except Exception as e:
            logger.error(f"Error in handle_join: {str(e)}")
            emit('error', {'message': 'Error joining room'})

    @socketio.on('connect')
    def handle_connect():
        """Handle socket connection"""
        logger.info('Client attempting to connect')
        
        try:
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

            # Log connection details for debugging
            logger.info(f'Client connected successfully. Transport: {request.args.get("transport")}, ' 
                       f'IP: {request.remote_addr}, SID: {request.sid}')
            
            # Monitor connection quality
            @socketio.on('pong')
            def handle_pong():
                logger.debug(f'Received pong from client {request.sid}')

        except Exception as e:
            logger.error(f'Error in handle_connect: {str(e)}')
            emit('error', {'message': 'Connection error occurred'})
            return

    @socketio.on('disconnect')
    def handle_disconnect():
        """Handle socket disconnection"""
        try:
            user_email = session.get('user_email')
            room_name = session.get('room_name')
            nickname = session.get('nickname', 'Unknown User')
            
            # Log disconnect reason
            disconnect_reason = request.args.get('disconnect_reason', 'unknown')
            logger.info(f'Client disconnecting. Reason: {disconnect_reason}, ' 
                       f'Transport: {request.args.get("transport")}, SID: {request.sid}')

            if not user_email:
                return

            # Update connection tracking
            if user_email in user_connections:
                user_connections[user_email].pop(request.sid, None)
                remaining_connections = len(user_connections[user_email])

                if remaining_connections == 0:
                    # Remove from user_connections if no connections remain
                    user_connections.pop(user_email)
                    
                    # Update active_users
                    if user_email in active_users:
                        active_users.pop(user_email)

                    # Handle room cleanup
                    if room_name and room_name in active_rooms:
                        room = active_rooms[room_name]
                        room['participants'].discard(user_email)

                        # Save all queues to database if this is the last user
                        if room['pipeline'] and hasattr(room['pipeline'], 'memory_manager'):
                            room['pipeline'].memory_manager.save_all_queues(room_name)

                        # Notify others that user has left
                        leave_message = {
                            'user': 'System',
                            'user_id': 'system',
                            'text': f"{nickname} has left the chat.",
                            'timestamp': time.time(),
                            'message_id': f"system:leave:{time.time()}"
                        }
                        emit('message', leave_message, room=room_name)
                        
                        # Update participants list after user leaves
                        update_participants_list(room_name)

                        # Only remove room if explicitly marked for deletion and empty
                        if not room['participants'] and room.get('marked_for_deletion', False):
                            active_rooms.pop(room_name, None)
                            logger.info(f"Room {room_name} removed as it was marked for deletion and is empty")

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
        participants = set()  # Use set to avoid duplicates
        
        # Get experiment manager for room info
        experiment_manager = get_experiment_manager()
        room_info = experiment_manager.experiment_data['rooms'].get(room_name)
        
        try:
            # Get team info
            team_id = room_info.get('team_id') if room_info else None
            if not team_id:
                logger.error(f"No team_id found for room {room_name}")
                return
            
            team_data = experiment_manager.experiment_data['teams'].get(team_id)
            if not team_data:
                logger.error(f"No team data found for team {team_id}")
                return
            
            # First add all human participants
            for email in room['participants']:
                if email in active_users:
                    user_data = active_users[email]
                    participants.add(user_data['name'])
                    logger.debug(f"Added human participant: {user_data['name']}")
            
            # Add AI participant for treatment rooms
            if room_info and room_info['condition'] == 'treatment':
                # Get AI nickname from team data
                if 'nicknames' in team_data:
                    # AI nickname is always the last one in the nicknames list
                    ai_nickname = team_data['nicknames'][-1]
                    participants.add(ai_nickname)
                    logger.debug(f"Added AI participant: {ai_nickname}")
                else:
                    logger.error(f"No nicknames found in team data for team {team_id}")
            
            # Convert set to list and sort
            participant_list = list(participants)
            participant_list.sort()
            
            emit('update_participants', {
                'participants': participant_list
            }, room=room_name)
            
        except Exception as e:
            logger.error(f"Error updating participants list for room {room_name}: {str(e)}")

    @socketio.on('message')
    def handle_message(data):
        """Process incoming chat messages"""
        try:
            # Get connection-specific data using the current socket ID
            current_sid = request.sid
            user_email = None
            nickname = None
            room_name = None
            
            # Find the correct user data for this connection
            for email, connections in user_connections.items():
                if current_sid in connections:
                    connection_data = connections[current_sid]
                    user_email = connection_data['user_email']
                    nickname = connection_data['nickname']
                    room_name = connection_data['room_name']
                    break
            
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
            
            logger.info(f"Received message from {nickname} ({user_email}) with SID {current_sid}: {message_content}")
            
            # Get user info from cache
            user_info = get_user_info(room, user_email)
            
            # Immediately broadcast the user message to all clients in the room
            emit_msg = {
                'user': user_info['nickname'],  # Use nickname for display
                'user_id': user_email,  # Include email for identification
                'text': message_content,
                'timestamp': timestamp,
                'message_id': f"{user_email}:{message_content}:{timestamp}",  # Consistent message ID format
                'name': user_info['nickname'],  # Add name field for consistency
                'nickname': user_info['nickname']  # Keep nickname field for backward compatibility
            }
            
            # Add retry logic for message emission
            max_retries = 3
            retry_delay = 1  # seconds
            
            for attempt in range(max_retries):
                try:
                    emit('message', emit_msg, room=room_name, include_self=False)  # Don't include sender
                    break
                except Exception as e:
                    if attempt == max_retries - 1:
                        logger.error(f"Failed to emit user message after {max_retries} attempts: {str(e)}")
                        emit('error', {'message': 'Failed to send message'})
                        return
                    time.sleep(retry_delay)
            
            # Process message through pipeline for AI response if appropriate
            if room['pipeline']:
                # Create message object with user_email for identification
                message = Message(
                    content=message_content,
                    user_id=user_email,  # Use email for identification
                    channel_name=room_name,
                    ts=timestamp,
                    type='chat',
                    role='user'
                )
                
                # Create user profile dict for the pipeline
                user_profile_dict = {
                    'user_id': user_email,
                    'name': user_info['nickname'],  # Use nickname from cache
                    'room_id': room_name
                }
                
                # Get room condition from experiment data
                experiment_manager = get_experiment_manager()
                room_info = experiment_manager.experiment_data['rooms'].get(room_name)
                
                # Process message through pipeline for both conditions
                response = None
                try:
                    # Stop any ongoing message processing before starting new one
                    if hasattr(room['pipeline'], 'stop'):
                        room['pipeline'].stop()
                    
                    response = room['pipeline'].process_message(message, user_profile_dict)
                except Exception as e:
                    logger.error(f"Error processing message through pipeline: {str(e)}")
                    emit('error', {'message': 'Error processing message'})
                    return
                
                # Only handle AI responses for treatment condition
                if room_info and room_info['condition'] == 'treatment' and response:
                    # Get AI nickname from room cache
                    ai_nickname = get_ai_nickname(room)
                    if not ai_nickname:
                        # Fallback to experiment data
                        try:
                            team_id = session.get('team_id')
                            if team_id in experiment_manager.experiment_data['teams']:
                                team_data = experiment_manager.experiment_data['teams'][team_id]
                                if 'nicknames' in team_data and len(team_data['nicknames']) > 0:
                                    ai_nickname = team_data['nicknames'][-1]
                                    set_ai_nickname(room, ai_nickname)
                        except Exception as e:
                            logger.error(f"Error getting AI nickname: {str(e)}")
                            ai_nickname = 'AI Assistant'  # Consistent fallback
                    
                    # Prepare AI message
                    ai_timestamp = time.time()
                    ai_message = {
                        'user': ai_nickname,
                        'user_id': 'assistant',  # Consistent AI user ID
                        'text': response,
                        'timestamp': ai_timestamp,
                        'message_id': f"assistant:{response}:{ai_timestamp}",
                        'name': ai_nickname,  # Add name field for consistency
                        'nickname': ai_nickname  # Keep nickname field for backward compatibility
                    }
                    
                    # Add retry logic for AI message emission
                    for attempt in range(max_retries):
                        try:
                            emit('message', ai_message, room=room_name)
                            logger.info(f"Successfully emitted AI response: {response}")
                            break
                        except Exception as e:
                            if attempt == max_retries - 1:
                                logger.error(f"Failed to emit AI response after {max_retries} attempts: {str(e)}")
                                emit('error', {'message': 'Failed to send AI response'})
                                return
                            time.sleep(retry_delay)
                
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
            
            # Save all queues to database
            room = active_rooms[room_name]
            if room['pipeline'] and hasattr(room['pipeline'], 'memory_manager'):
                room['pipeline'].memory_manager.save_all_queues(room_name)
            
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
