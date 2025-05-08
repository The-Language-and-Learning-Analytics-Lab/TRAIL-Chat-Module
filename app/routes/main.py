from flask import Blueprint, render_template, redirect, url_for, session, flash, request, current_app
from ..state import active_rooms, active_users
from ..utils import create_pipeline, create_room_dict
from ..services.personality import personality_to_behavior
from typing import Dict, Any, List, Optional
import logging
import time
import uuid


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

main_bp = Blueprint('main', __name__)

@main_bp.route('/')
def index():
    """
    Render the main landing page
    ---
    tags:
      - pages
    responses:
      200:
        description: The main landing page with list of active rooms
        schema:
          type: object
          properties:
            rooms:
              type: object
              description: Dictionary of active chat rooms
    """
    return render_template('index.html', rooms=active_rooms)

@main_bp.route('/create_room', methods=['POST'])
def create_room():
    """
    Create a new chat room
    ---
    tags:
      - rooms
    parameters:
      - name: room_name
        in: formData
        type: string
        required: true
        description: The name of the chat room to create
      - name: name
        in: formData
        type: string
        required: true
        description: The username of the room creator
    responses:
      302:
        description: Redirect to chat page on success
      500:
        description: Failed to create room
        schema:
          type: string
    """
    room_name = None
    user_name = None

    if request.is_json:
        data = request.get_json()
        room_name = data.get('room_name')
        user_name = data.get('name')
    else:
        room_name = request.form.get('room_name')
        user_name = request.form.get('name')
    
    if not room_name or not user_name:
        logger.info("room_name or user_name is None")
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
    """
    Render the chat interface for a room
    ---
    tags:
      - pages
    responses:
      200:
        description: The chat interface page
        schema:
          type: object
          properties:
            username:
              type: string
              description: Current user's name
            room_name:
              type: string
              description: Name of the chat room
            room_id:
              type: string
              description: Unique identifier of the room
            personality:
              type: object
              description: Room's AI personality settings
            task:
              type: object
              description: Room's task information
            participants:
              type: array
              items:
                type: string
              description: List of participant names
            share_url:
              type: string
              description: Shareable URL for the room
            behavior_map:
              type: object
              description: AI behavior mapping
      302:
        description: Redirect to index if not in a room
    """
    if 'user_id' not in session or 'room_id' not in session:
        logger.warning("From GET /chat -> user_id or room_id not in session")
        return redirect(url_for('main.index'))
    
    room_id = session['room_id']
    if room_id not in active_rooms:
        logger.warning("FROM GET /chat -> user_id not in active rooms")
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
def join_room_link(room_id: str):
    """
    Handle joining a room via shareable link
    ---
    tags:
      - rooms
    parameters:
      - name: room_id
        in: path
        type: string
        required: true
        description: The unique identifier of the room to join
    responses:
      200:
        description: The join room page
        schema:
          type: object
          properties:
            room_name:
              type: string
              description: Name of the room
            room_id:
              type: string
              description: Unique identifier of the room
      302:
        description: Redirect to index if room not found
    """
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
    """
    Join an existing chat room
    ---
    tags:
      - rooms
    parameters:
      - name: name
        in: formData
        type: string
        required: true
        description: The username of the joining user
      - name: room_id
        in: formData
        type: string
        required: true
        description: The ID of the room to join
    responses:
      302:
        description: Redirect to chat page on success
    """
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
    """
    Handle the form submission for joining a room
    ---
    tags:
      - rooms
    parameters:
      - name: username
        in: formData
        type: string
        required: true
        description: The username of the joining user
      - name: room_id
        in: formData
        type: string
        required: true
        description: The ID of the room to join
    responses:
      302:
        description: Redirect to chat page on success
    """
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
