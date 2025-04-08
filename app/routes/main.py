from flask import Blueprint, render_template, redirect, url_for, session, flash, request, current_app
from ..state import active_rooms, active_users
from ..utils import create_pipeline, create_room_dict
from ..services.personality import personality_to_behavior
import logging
import time
import uuid


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    return render_template('index.html', rooms=active_rooms)

@main_bp.route('/create_room', methods=['POST'])
def create_room():
    room_name = request.form.get('room_name')
    user_name = request.form.get('name')
    
    if not room_name or not user_name:
        return redirect(url_for('main.index'))
    
    # Create new room
    room_id = str(uuid.uuid4())
    pipeline = create_pipeline()
    
    if not pipeline:
        return "Failed to create room: AI assistant not properly configured", 500
    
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
    
    return redirect(url_for('main.chat'))


@main_bp.route('/chat')
def chat():
    if 'user_id' not in session or 'room_id' not in session:
        return redirect(url_for('main.index'))
    
    room_id = session['room_id']
    if room_id not in active_rooms:
        return redirect(url_for('main.index'))
    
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
    for uid in room['participants']:
        if uid in active_users:
            participant_names.append(active_users[uid]['name'])
        else:
            # Handle missing users by removing them from participants
            room['participants'].remove(uid)
    
    # Clean up any disconnected participants
    connected_participants = set()
    for uid in room['participants']:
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


@main_bp.route('/join/<room_id>')
def join_room_link(room_id):
    """Handle joining a room via shareable link"""
    # Log the room_id and active rooms for debugging
    logger.info(f"Attempting to join room: {room_id}")
    logger.info(f"Active rooms: {list(active_rooms.keys())}")
    
    if room_id not in active_rooms:
        logger.warning(f"Room {room_id} not found in active rooms")
        flash('This chat room is no longer active.')
        return redirect(url_for('main.index'))
    
    room = active_rooms[room_id]
    logger.info(f"Found room: {room['name']}")
    
    return render_template('join.html', 
                         room_name=room['name'],
                         room_id=room_id)

@main_bp.route('/join', methods=['POST'])
def join():
    if request.method == 'POST':
        user_name = request.form.get('name')
        room_id = request.form.get('room_id')
        
        if not user_name or not room_id:
            flash('Please enter your name and room ID')
            return redirect(url_for('main.index'))
        
        if room_id not in active_rooms:
            flash('Room not found')
            return redirect(url_for('main.index'))
        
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
        for uid in room['participants']:
            if uid in active_users:
                participant_names.append(active_users[uid]['name'])
            else:
                # Handle missing users by removing them from participants
                room['participants'].remove(uid)
        
        current_app.socketio.emit('update_participants', {
            'participants': participant_names
        }, room=room_id)
        
        return redirect(url_for('main.chat'))

@main_bp.route('/join_room', methods=['POST'])
def join_room_post():
    """Handle the form submission for joining a room"""
    username = request.form.get('username')
    room_id = request.form.get('room_id')
    
    if not username:
        flash('Please enter a username')
        return redirect(url_for('main.join_room_link', room_id=room_id))
    
    if room_id not in active_rooms:
        flash('This room no longer exists')
        return redirect(url_for('main.index'))
    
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
    
    return redirect(url_for('main.chat'))
