from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from models.models import Message
from flask_socketio import SocketIO, emit, join_room, leave_room
from pipelines.web_pipeline import WebPipeline
from models.web_config import WebBotConfig
from core.personality import (
    load_personality_from_json, 
    default_personality, 
    personality_to_behavior, 
    generate_name_and_summary
)
from core.database_manager import DatabaseManager
import os
from dotenv import load_dotenv
from pathlib import Path
import logging
import shutil
import json
import time
import uuid
import socket
from html.parser import HTMLParser
import threading

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask and Socket.IO
app = Flask(__name__)
app.secret_key = os.urandom(24)
app.config['SESSION_COOKIE_SECURE'] = False
app.config['SESSION_COOKIE_HTTPONLY'] = False
app.config['PERMANENT_SESSION_LIFETIME'] = 3600 * 24  # Increase session lifetime to 24 hours
socketio = SocketIO(
    app, 
    cors_allowed_origins="*", 
    always_connect=True,
    ping_timeout=60,  # Increase ping timeout
    ping_interval=25,  # Decrease ping interval for more frequent checks
    reconnection=True,
    reconnection_attempts=10,
    reconnection_delay=1,
    reconnection_delay_max=5
)

# Add these headers to all responses
@app.after_request
def after_request(response):
    response.headers.add('Access-Control-Allow-Origin', '*')
    response.headers.add('Access-Control-Allow-Headers', 'Content-Type,Authorization')
    response.headers.add('Access-Control-Allow-Methods', 'GET,PUT,POST,DELETE,OPTIONS')
    return response

# Store active rooms and users
active_rooms = {}  # {room_id: {'name': str, 'pipeline': WebPipeline, 'participants': set(), 'messages': list}}
active_users = {}  # {user_id: {'name': str, 'room_id': str}}

# Store collaborative documents
collaborative_docs = {}  # {room_id: {'content': str, 'last_updated': timestamp}}

# Ensure required directories exist
current_dir = Path(__file__).parent
config_dir = current_dir / 'config'
data_dir = current_dir / 'data'
cache_dir = current_dir / 'cache'
config_dir.mkdir(exist_ok=True)
data_dir.mkdir(exist_ok=True)
cache_dir.mkdir(exist_ok=True)

# Load environment variables from Bolt/.env
env_path = current_dir / '.env'
load_dotenv(dotenv_path=env_path)
logger.info(f"Loading .env from: {env_path}")

# HTML tag stripping utility
class MLStripper(HTMLParser):
    def __init__(self):
        super().__init__()
        self.reset()
        self.strict = False
        self.convert_charrefs = True
        self.text = []
    
    def handle_data(self, d):
        self.text.append(d)
    
    def get_data(self):
        return ''.join(self.text)

def strip_tags(html):
    s = MLStripper()
    s.feed(html)
    return s.get_data()

def create_pipeline():
    """Create a new pipeline instance"""
    try:
        config = WebBotConfig.from_env(os.environ)
        if not config.openai_api_key:
            logger.error("OpenAI API key is not set in environment variables")
            return None
        
        logger.info(f"Creating pipeline with OpenAI model: {config.openai_model}")
        
        # Create pipeline without room name initially
        try:
            pipeline = WebPipeline(config)
            logger.info("Successfully initialized pipeline")
            return pipeline
        except Exception as e:
            logger.error(f"Error creating WebPipeline instance: {str(e)}", exc_info=True)
            return None
    except Exception as e:
        logger.error(f"Error initializing pipeline configuration: {str(e)}", exc_info=True)
        return None

def create_room_dict(room_name, pipeline):
    """Create a new room dictionary with all required fields"""
    # Update pipeline with room name
    pipeline.room_name = room_name
    
    # Save initial personality to database
    if pipeline and pipeline.db_manager:
        pipeline.db_manager.save_persona(room_name, pipeline.personality)
    
    return {
        'name': room_name,
        'pipeline': pipeline,
        'participants': set(),
        'messages': []  # Store message history: [{'user': str, 'text': str}]
    }

@app.route('/')
def index():
    return render_template('index.html', rooms=active_rooms)

@app.route('/create_room', methods=['POST'])
def create_room():
    room_name = request.form.get('room_name')
    user_name = request.form.get('name')
    
    if not room_name or not user_name:
        flash('Please enter both your name and a room name')
        return redirect(url_for('index'))
    
    # Check if OpenAI API key is set
    if not os.environ.get('OPENAI_API_KEY'):
        flash('OpenAI API key is not set. Please set the OPENAI_API_KEY environment variable.')
        return redirect(url_for('index'))
    
    # Create new room
    room_id = str(uuid.uuid4())
    pipeline = create_pipeline()
    
    if not pipeline:
        logger.error("Failed to create pipeline for room creation")
        flash('Failed to create room: AI assistant not properly configured. Check server logs for details.')
        return redirect(url_for('index'))
    
    active_rooms[room_id] = create_room_dict(room_name, pipeline)
    room = active_rooms[room_id]
    
    # Create user and add to room
    user_id = f"web_user_{int(time.time())}"
    session['user_id'] = user_id
    session['name'] = user_name
    session['room_id'] = room_id
    
    # Save user to database
    if pipeline and pipeline.db_manager:
        pipeline.db_manager.save_user(user_id, user_name, time.time(), room_id)
    
    active_users[user_id] = {
        'name': user_name,
        'room_id': room_id
    }
    room['participants'].add(user_id)
    
    # Add system message about room creation
    room['messages'].append({
        'user': 'System',
        'text': f"Room '{room_name}' created"
    })
    
    logger.info(f"Room '{room_name}' (ID: {room_id}) created successfully by user '{user_name}' (ID: {user_id})")
    return redirect(url_for('chat'))

@socketio.on('join')
def handle_join(data):
    """Handle user joining a chat room"""
    # Add debug logging
    app.logger.info(f"Join event received with data type: {type(data)}")
    
    user_id = session.get('user_id')
    if not user_id:
        user_id = str(uuid.uuid4())
        session['user_id'] = user_id
    
    # Extract room_id and username based on data type
    room_id = None
    username = None
    
    try:
        # Handle string case (just room_id)
        if isinstance(data, str):
            room_id = data
            username = session.get('name')
        
        # Handle dictionary case
        elif isinstance(data, dict) and 'room_id' in data:
            room_id = data['room_id']
            username = data.get('username') or session.get('name')
        
        # Handle tuple or list case (from Socket.IO)
        elif isinstance(data, (tuple, list)) and len(data) > 0:
            # First element might be room_id
            room_id = data[0]
            username = session.get('name')
        
        # Handle any other case
        else:
            # Try to get room_id from session
            room_id = session.get('room_id')
            username = session.get('name')
    
    except Exception as e:
        app.logger.error(f"Error parsing join data: {str(e)}")
        emit('system_message', {'message': 'Error processing join request'})
        return
    
    # Validate required data
    if not room_id or not username:
        emit('system_message', {'message': 'Invalid room ID or username'})
        return
    
    # Check if room exists
    room = active_rooms.get(room_id)
    if not room:
        emit('system_message', {'message': 'Room does not exist'})
        return
    
    # Update user info
    active_users[user_id] = {
        'name': username,
        'room_id': room_id,
        'sid': request.sid
    }
    
    # Clear any pending removal flag if user is reconnecting
    active_users[user_id].pop('pending_removal', None)
    active_users[user_id].pop('disconnect_time', None)
    
    # Add user to room participants
    room['participants'].add(user_id)
    
    # Join the Socket.IO room
    join_room(room_id)
    
    # Send chat history to the new user
    for message in room['messages']:
        # Only send valid messages
        if 'user' in message and message['user'] and 'text' in message and message['text']:
            emit('message', message)
    
    # Notify others that user has joined
    join_message = {
        'user': 'System',
        'text': f"{username} has joined the chat."
    }
    emit('message', join_message, room=room_id, include_self=False)
    room['messages'].append(join_message)
    
    # Send current participants list
    participant_names = []
    # Create a copy of the participants set to avoid modifying during iteration
    participants_to_check = list(room['participants'])
    for uid in participants_to_check:
        if uid in active_users:
            participant_names.append(active_users[uid]['name'])
    
    emit('update_participants', {
        'participants': participant_names
    }, room=room_id)
    
    app.logger.info(f"User {username} (ID: {user_id}) joined room {room_id}")
    
    # Store room_id in session
    session['room_id'] = room_id

@socketio.on('reconnect')
def handle_reconnect():
    """Handle client reconnection"""
    user_id = session.get('user_id')
    if user_id:
        # Update the socket ID for the reconnected user
        if user_id in active_users:
            active_users[user_id]['sid'] = request.sid
            app.logger.info(f"Client reconnected: {user_id} (SID: {request.sid})")
            
            # Rejoin rooms if the user was in any
            for room_id, room in active_rooms.items():
                if user_id in room['participants']:
                    join_room(room_id)
                    emit('system_message', {'message': f"Reconnected to room: {room['name']}"})
        else:
            # If user was removed from active_users, add them back
            active_users[user_id] = {'sid': request.sid}
            app.logger.info(f"Client reconnected and readded: {user_id} (SID: {request.sid})")
    
    emit('system_message', {'message': 'Reconnected to server'})

@socketio.on('disconnect')
def handle_disconnect():
    """Handle client disconnection with a grace period for reconnection"""
    user_id = session.get('user_id')
    if not user_id or user_id not in active_users:
        app.logger.info(f"Disconnect: Unknown user or user not in active_users")
        return
    
    app.logger.info(f"Client disconnected: {user_id} (SID: {request.sid})")
    
    # Store disconnect time to allow for reconnection grace period
    active_users[user_id]['disconnect_time'] = time.time()
    
    # Don't immediately remove from rooms - set a flag for pending removal
    active_users[user_id]['pending_removal'] = True
    
    # Schedule a delayed cleanup task to check if user reconnects
    # This will be handled by a background task

@socketio.on('message')
def handle_message(data):
    """Process incoming chat messages"""
    try:
        app.logger.info(f"Message event received with data type: {type(data)}")
        
        # Extract user ID and room ID from session
        user_id = session.get('user_id')
        room_id = session.get('room_id')
        
        if not user_id or not room_id:
            emit('error', {'message': 'User not authenticated or room not joined'})
            return
        
        if room_id not in active_rooms:
            emit('error', {'message': 'Room not found'})
            return
            
        room = active_rooms[room_id]
        
        # Get the user name
        user_name = active_users[user_id]['name'] if user_id in active_users else 'Unknown User'
        
        # Extract message content based on data type
        message_content = ""
        
        # Handle string case (just message content)
        if isinstance(data, str):
            message_content = data
        
        # Handle dictionary case
        elif isinstance(data, dict):
            message_content = data.get('text', '')
        
        # Handle tuple or list case (from Socket.IO)
        elif isinstance(data, (tuple, list)) and len(data) > 0:
            # First element might be message content
            message_content = data[0] if isinstance(data[0], str) else ""
        
        if not message_content:
            app.logger.warning(f"Empty message content from user {user_name}")
            return
        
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
        if room['pipeline'] and room['pipeline'].db_manager:
            room['pipeline'].db_manager.save_message(message)
        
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
        
        # Process message through pipeline if available
        if room['pipeline']:
            # Get the document content if available
            document_content = None
            if room_id in collaborative_docs:
                document_content = collaborative_docs[room_id].get('content', '')
                
            # Process the message and get a response
            response = room['pipeline'].process_message(message, user_profile_dict, document_content)
            
            # If we got a response, broadcast it to the room
            if response:
                # Check if the response contains a document reference marker
                document_referenced = False
                if '[DOCUMENT_REFERENCED]' in response:
                    document_referenced = True
                    # We'll keep the marker in the text and let the client handle it
                
                ai_msg = {
                    'user': 'AI Teammate',
                    'text': response,
                    'document_referenced': document_referenced
                }
                emit('message', ai_msg, room=room_id)
                
                # Store AI message in room history
                room['messages'].append(ai_msg)
                
                # Check if the response contains a document reference marker
                if '[DOCUMENT_REFERENCED]' in response:
                    # Remove the marker from the displayed message
                    clean_response = response.replace('[DOCUMENT_REFERENCED]\n', '')
                    
                    # Notify clients that the document was referenced
                    emit('document_referenced', {
                        'referenced': True,
                        'message': clean_response
                    }, room=room_id)
        
    except Exception as e:
        logger.error(f"Error processing message: {str(e)}", exc_info=True)
        emit('error', {'message': 'Error processing message'})

@socketio.on('update_personality')
def handle_personality_update(data):
    # Ensure data is a dictionary
    if not isinstance(data, dict):
        return
        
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

@app.route('/join/<room_id>')
def join_room_link(room_id):
    """Handle joining a room via shareable link"""
    # Log the room_id and active rooms for debugging
    logger.info(f"Attempting to join room: {room_id}")
    logger.info(f"Active rooms: {list(active_rooms.keys())}")
    
    if room_id not in active_rooms:
        logger.warning(f"Room {room_id} not found in active rooms")
        flash('This chat room is no longer active.')
        return redirect(url_for('index'))
    
    room = active_rooms[room_id]
    logger.info(f"Found room: {room['name']}")
    
    return render_template('join.html', 
                         room_name=room['name'],
                         room_id=room_id)

@app.route('/join_room', methods=['POST'])
def join_room_post():
    """Handle the form submission for joining a room"""
    username = request.form.get('username')
    room_id = request.form.get('room_id')
    
    if not username:
        flash('Please enter a username')
        return redirect(url_for('join_room_link', room_id=room_id))
    
    if room_id not in active_rooms:
        flash('This room no longer exists')
        return redirect(url_for('index'))
    
    # Create user and add to room
    user_id = f"web_user_{int(time.time())}"
    session['user_id'] = user_id
    session['name'] = username
    session['room_id'] = room_id  # Use room_id instead of room
    
    # Save user to database
    room = active_rooms[room_id]
    if room['pipeline'] and room['pipeline'].db_manager:
        room['pipeline'].db_manager.save_user(user_id, username, time.time(), room_id)
    
    active_users[user_id] = {
        'name': username,
        'room_id': room_id
    }
    room['participants'].add(user_id)
    
    return redirect(url_for('chat'))

@app.route('/api/rooms/<room_id>/messages')
def get_room_messages(room_id):
    """API endpoint to get messages for a room"""
    if room_id not in active_rooms:
        return jsonify([])
    
    room = active_rooms[room_id]
    
    # Get messages from database first if available
    db_messages = []
    if room['pipeline'] and room['pipeline'].db_manager:
        # Query database for messages with this room_id
        db_messages = room['pipeline'].db_manager.get_history({
            'room_id': room_id,
            'limit': 100  # Limit to latest 100 messages
        })
    
    # If we have database messages, use those
    if db_messages:
        valid_messages = []
        for msg in db_messages:
            # Get user name from user_id if possible
            user_name = "Unknown User"
            if room['pipeline'] and room['pipeline'].db_manager:
                db_user_name = room['pipeline'].db_manager.get_user_name(msg['user_id'])
                if db_user_name:
                    user_name = db_user_name
            elif msg['user_id'] in active_users:
                user_name = active_users[msg['user_id']]['name']
            
            # Special names for system and AI
            if msg['user_id'] == 'system':
                user_name = 'System'
            elif msg.get('role') == 'assistant':
                user_name = 'AI Teammate'
                
            valid_messages.append({
                'user_id': user_name,
                'content': msg['content'],
                'role': msg.get('role', 'user')
            })
        
        return jsonify(valid_messages)
    
    # Fallback to in-memory messages if no database results
    valid_messages = []
    for msg in room['messages']:
        if 'user' in msg and msg['user'] and 'text' in msg and msg['text']:
            # Convert to API format
            valid_messages.append({
                'user_id': msg['user'],
                'content': msg['text'],
                'role': 'user' if msg['user'] != 'AI Teammate' and msg['user'] != 'System' else 
                       ('assistant' if msg['user'] == 'AI Teammate' else 'system')
            })
    
    return jsonify(valid_messages)

def get_local_ip():
    """Get the local network IP address of the machine."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception as e:
        logger.error(f"Error obtaining local IP: {str(e)}", exc_info=True)
        return "Unable to determine local IP"

def get_all_local_ips():
    """Get all possible local network IPs of the machine."""
    try:
        # Get the preferred outbound IP
        preferred_ip = get_local_ip()
        
        # Also get all available IPs
        import socket
        hostname = socket.gethostname()
        all_ips = socket.gethostbyname_ex(hostname)[2]
        
        # Add loopback address for local testing
        all_ips.append('127.0.0.1')
        
        # Ensure preferred IP is included and at the front
        if preferred_ip in all_ips:
            all_ips.remove(preferred_ip)
        all_ips.insert(0, preferred_ip)
        
        return all_ips
    except Exception as e:
        logger.error(f"Error obtaining local IPs: {str(e)}", exc_info=True)
        return ["127.0.0.1"]  # Fallback to localhost

@socketio.on('collaboration')
def handle_collaboration(data):
    """Handle collaborative document updates"""
    # Ensure data is a dictionary
    if not isinstance(data, dict):
        return
        
    if 'room_id' not in data or 'update' not in data:
        return
    
    room_id = data['room_id']
    update = data['update']
    user_id = session.get('user_id')
    
    if not user_id or room_id not in active_rooms:
        return
    
    # Store the update in memory if it's a content update
    if update.get('type') == 'content':
        if room_id not in collaborative_docs:
            collaborative_docs[room_id] = {
                'content': '',
                'last_updated': time.time()
            }
        
        collaborative_docs[room_id]['content'] = update.get('content', '')
        collaborative_docs[room_id]['last_updated'] = time.time()
    
    # Get the user's name
    user_name = active_users[user_id]['name'] if user_id in active_users else 'Unknown User'
    
    # Broadcast the update to all clients in the collaboration room except the sender
    emit('collaboration', {
        'update': update,
        'user_id': user_id,
        'username': user_name
    }, room=f"collab_{room_id}", skip_sid=request.sid)
    
    # Log the update
    logger.info(f"Collaboration update in room {room_id} by user {user_id}")

@app.route('/api/rooms/<room_id>/document', methods=['GET'])
def get_room_document(room_id):
    """Get the current state of the collaborative document for a room"""
    if room_id not in active_rooms:
        return jsonify({'error': 'Room not found'}), 404
    
    if room_id not in collaborative_docs:
        collaborative_docs[room_id] = {
            'content': '',
            'last_updated': time.time()
        }
    
    # Check if plain text is requested
    plain_text = request.args.get('plain_text', 'false').lower() == 'true'
    
    if plain_text:
        # Strip HTML tags to get plain text
        content = strip_tags(collaborative_docs[room_id]['content'])
        return jsonify({
            'content': content,
            'last_updated': collaborative_docs[room_id]['last_updated'],
            'format': 'plain_text'
        })
    else:
        return jsonify({
            'content': collaborative_docs[room_id]['content'],
            'last_updated': collaborative_docs[room_id]['last_updated'],
            'format': 'html'
        })

@app.route('/api/rooms/<room_id>/document', methods=['POST'])
def update_room_document(room_id):
    """Update the content of the collaborative document for a room"""
    if room_id not in active_rooms:
        return jsonify({'error': 'Room not found'}), 404
    
    user_id = session.get('user_id')
    if not user_id:
        return jsonify({'error': 'Not authenticated'}), 401
    
    data = request.json
    if not data or 'content' not in data:
        return jsonify({'error': 'Invalid request'}), 400
    
    if room_id not in collaborative_docs:
        collaborative_docs[room_id] = {
            'content': '',
            'last_updated': time.time()
        }
    
    collaborative_docs[room_id]['content'] = data['content']
    collaborative_docs[room_id]['last_updated'] = time.time()
    
    # Notify all clients in the room about the update
    socketio.emit('document_updated', {
        'user_id': user_id,
        'timestamp': collaborative_docs[room_id]['last_updated']
    }, room=room_id)
    
    return jsonify({'success': True})

@socketio.on('join_collaboration')
def join_collaboration(data):
    """Handle a client joining the collaboration for a specific room"""
    app.logger.info(f"Join collaboration event received with data type: {type(data)}")
    
    # Extract room_id based on data type
    room_id = None
    
    try:
        # Handle string case (just room_id)
        if isinstance(data, str):
            room_id = data
        
        # Handle dictionary case
        elif isinstance(data, dict) and 'room_id' in data:
            room_id = data['room_id']
        
        # Handle tuple or list case (from Socket.IO)
        elif isinstance(data, (tuple, list)) and len(data) > 0:
            # First element might be room_id
            room_id = data[0]
        
        # Handle any other case
        else:
            # Try to get room_id from session
            room_id = session.get('room_id')
    
    except Exception as e:
        app.logger.error(f"Error parsing join_collaboration data: {str(e)}")
        emit('collaboration_error', {'message': 'Error processing join request'})
        return
    
    if not room_id:
        emit('collaboration_error', {'message': 'Room ID not provided'})
        return
    
    user_id = session.get('user_id')
    
    if not user_id or room_id not in active_rooms:
        emit('collaboration_error', {'message': 'Not authorized or room not found'})
        return
    
    # Join the collaboration room
    join_room(f"collab_{room_id}")
    
    # Log the join
    logger.info(f"User {user_id} joined collaboration for room {room_id}")
    
    # Get the user's name
    user_name = active_users[user_id]['name'] if user_id in active_users else 'Unknown User'
    
    # Notify others that a new user has joined the collaboration
    emit('collaboration_user_joined', {
        'user_id': user_id,
        'name': user_name
    }, room=f"collab_{room_id}", include_self=False)
    
    # Send the current document state to the user
    if room_id in collaborative_docs:
        emit('collaboration_document', {
            'content': collaborative_docs[room_id]['content'],
            'last_updated': collaborative_docs[room_id]['last_updated']
        })
    else:
        collaborative_docs[room_id] = {
            'content': '<p>Start typing your team\'s solution here...</p>',
            'last_updated': time.time()
        }
        emit('collaboration_document', {
            'content': collaborative_docs[room_id]['content'],
            'last_updated': collaborative_docs[room_id]['last_updated']
        })

@socketio.on('leave_collaboration')
def leave_collaboration(data):
    """Handle a client leaving the collaboration for a specific room"""
    app.logger.info(f"Leave collaboration event received with data type: {type(data)}")
    
    # Extract room_id based on data type
    room_id = None
    
    try:
        # Handle string case (just room_id)
        if isinstance(data, str):
            room_id = data
        
        # Handle dictionary case
        elif isinstance(data, dict) and 'room_id' in data:
            room_id = data['room_id']
        
        # Handle tuple or list case (from Socket.IO)
        elif isinstance(data, (tuple, list)) and len(data) > 0:
            # First element might be room_id
            room_id = data[0]
        
        # Handle any other case
        else:
            # Try to get room_id from session
            room_id = session.get('room_id')
    
    except Exception as e:
        app.logger.error(f"Error parsing leave_collaboration data: {str(e)}")
        return
    
    if not room_id:
        return
    
    user_id = session.get('user_id')
    
    if not user_id:
        return
    
    # Get the user's name
    user_name = active_users[user_id]['name'] if user_id in active_users else 'Unknown User'
    
    # Leave the collaboration room
    leave_room(f"collab_{room_id}")
    
    # Log the leave
    logger.info(f"User {user_id} left collaboration for room {room_id}")
    
    # Notify others that a user has left the collaboration
    emit('collaboration_user_left', {
        'user_id': user_id,
        'name': user_name
    }, room=f"collab_{room_id}")

# Add a background task to clean up disconnected users
def cleanup_disconnected_users():
    """Background task to clean up users who haven't reconnected within the grace period"""
    while True:
        current_time = time.time()
        users_to_remove = []
        
        # Check for users who have been disconnected longer than the grace period
        for user_id, user_info in active_users.items():
            if user_info.get('pending_removal') and 'disconnect_time' in user_info:
                # Grace period of 30 seconds for reconnection
                if current_time - user_info['disconnect_time'] > 30:
                    users_to_remove.append(user_id)
        
        # Process removals
        for user_id in users_to_remove:
            user_info = active_users.get(user_id)
            if not user_info:
                continue
                
            # Check if user was in any rooms
            for room_id, room in active_rooms.items():
                if user_id in room['participants']:
                    # Create a copy of the set to avoid modification during iteration
                    participants_copy = list(room['participants'])
                    
                    # Remove user from room participants
                    if user_id in room['participants']:
                        room['participants'].remove(user_id)
                        
                    # Notify others in the room
                    if user_info.get('name'):
                        leave_message = {
                            'user': 'System',
                            'text': f"{user_info['name']} has left the chat."
                        }
                        socketio.emit('message', leave_message, room=room_id)
                        room['messages'].append(leave_message)
                    
                    # Update participants list for everyone in the room
                    participant_names = []
                    for uid in participants_copy:
                        if uid != user_id and uid in active_users:
                            participant_names.append(active_users[uid]['name'])
                    
                    socketio.emit('update_participants', {
                        'participants': participant_names
                    }, room=room_id)
            
            # Finally remove user from active_users
            del active_users[user_id]
            app.logger.info(f"Removed disconnected user after grace period: {user_id}")
        
        # Sleep for a short time before checking again
        time.sleep(5)

# Start the background cleanup task when the app starts
cleanup_thread = threading.Thread(target=cleanup_disconnected_users, daemon=True)
cleanup_thread.start()

@app.route('/join', methods=['POST'])
def join():
    if request.method == 'POST':
        user_name = request.form.get('name')
        room_id = request.form.get('room_id')
        
        if not user_name or not room_id:
            flash('Please enter your name and room ID')
            return redirect(url_for('index'))
        
        if room_id not in active_rooms:
            flash('Room not found')
            return redirect(url_for('index'))
        
        user_id = f"web_user_{int(time.time())}"
        session['user_id'] = user_id
        session['name'] = user_name
        session['room_id'] = room_id
        
        # Save user to database
        room = active_rooms[room_id]
        if room['pipeline'] and room['pipeline'].db_manager:
            room['pipeline'].db_manager.save_user(user_id, user_name, time.time(), room_id)
        
        active_users[user_id] = {
            'name': user_name,
            'room_id': room_id
        }
        room['participants'].add(user_id)
        
        # Broadcast participant update to all users in the room
        participant_names = []
        # Create a copy of the participants set to avoid modifying during iteration
        participants_to_check = list(room['participants'])
        for uid in participants_to_check:
            if uid in active_users:
                participant_names.append(active_users[uid]['name'])
            else:
                # Handle missing users by removing them from participants
                room['participants'].remove(uid)
        
        socketio.emit('update_participants', {
            'participants': participant_names
        }, room=room_id)
        
        return redirect(url_for('chat'))

@app.route('/chat')
def chat():
    if 'user_id' not in session or 'room_id' not in session:
        return redirect(url_for('index'))
    
    room_id = session['room_id']
    if room_id not in active_rooms:
        return redirect(url_for('index'))
    
    room = active_rooms[room_id]
    personality = room['pipeline'].personality
    task = room['pipeline'].task
    
    # Get behavior map for the personality using personality_to_behavior
    behavior_map = personality_to_behavior(personality.traits)
    
    # Ensure user is in the room's participants
    user_id = session['user_id']
    if user_id not in room['participants']:
        room['participants'].add(user_id)
    
    # Get current participants' names
    participant_names = []
    # Create a copy of the participants set to avoid modifying during iteration
    participants_to_check = list(room['participants'])
    for uid in participants_to_check:
        if uid in active_users:
            participant_names.append(active_users[uid]['name'])
        else:
            # Handle missing users by removing them from participants
            room['participants'].remove(uid)
    
    # Clean up any disconnected participants
    connected_participants = set()
    for uid in list(room['participants']):
        if uid in active_users and active_users[uid]['room_id'] == room_id:
            connected_participants.add(uid)
    room['participants'] = connected_participants
    
    # Generate share URL
    share_url = request.url_root + 'join/' + room_id
    
    return render_template('chat.html', 
                         username=session['name'],
                         room_name=room['name'],
                         room_id=room_id,
                         personality=personality,
                         task=task,
                         participants=participant_names,
                         share_url=share_url,
                         behavior_map=behavior_map)

if __name__ == '__main__':
    port = 3000  # Use port 3000 which is less likely to be in use
    all_ips = get_all_local_ips()
    
    print("\n" + "="*50)
    print("   TRAIL CHAT APP SERVER STARTED")
    print("="*50)
    print("\nApp accessible at the following URLs:")
    print("-"*40)
    for ip in all_ips:
        print(f"  http://{ip}:{port}")
    print("-"*40)
    print("\nShare these URLs with devices on your local network")
    print("="*50 + "\n")
    
    logger.info(f"App accessible on local network at multiple IPs: {', '.join(all_ips)}")
    socketio.run(app, host='0.0.0.0', port=port, debug=False)  # Set debug to False for better security 