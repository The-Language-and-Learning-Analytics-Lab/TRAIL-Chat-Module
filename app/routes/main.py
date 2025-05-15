from flask import Blueprint, render_template, redirect, url_for, session, flash, request, current_app
from ..state import active_rooms, team_to_room_id
from ..utils import create_pipeline, create_room_dict
from ..services.personality import personality_to_behavior
from typing import Dict, Any, List, Optional
import logging
import time
import uuid
from pathlib import Path
import csv
from ..state import active_rooms, email_to_user_info, team_to_room_id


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
    #edit so that create room creates ALL of the rooms ahead of time before any users join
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
    Join an existing chat room using email lookup
    ---
    tags:
      - rooms
    parameters:
      - name: name
        in: formData
        type: string
        required: true
        description: The email address of the joining user
    responses:
      302:
        description: Redirect to chat page on success
    """
    email = request.form.get('name')  # Now used as email input
    if not email:
        flash('Please enter your email')
        return redirect(url_for('main.index'))

    # Look up user in CSV
    csv_path = Path('tests/team_assignment.csv')
    if not csv_path.exists():
        flash('Team assignment file not found.')
        return redirect(url_for('main.index'))

    matched_user = None
    with open(csv_path, newline='') as csvfile:
        reader = csv.DictReader(csvfile)
        for row in reader:
            if row['respondent_email'].strip().lower() == email.strip().lower():
                matched_user = row
                break

    if not matched_user:
        flash('Email not recognized.')
        return redirect(url_for('main.index'))

    nickname = matched_user['nickname']
    team_id = matched_user['team_id']
    condition = matched_user['condition']
    room_name = f"Team {team_id} ({condition})"

    # Find matching room
    room_id = None
    for rid, room in active_rooms.items():
        if room['name'] == room_name:
            room_id = rid
            break

    if not room_id:
        flash('Your team room is not yet active.')
        return redirect(url_for('main.index'))

    user_id = f"web_user_{int(time.time())}"
    session['user_id'] = user_id
    session['name'] = nickname
    session['room_id'] = room_id

    room = active_rooms[room_id]
    if room['pipeline'] and room['pipeline'].db_manager:
        room['pipeline'].db_manager.save_user(user_id, nickname, time.time(), room_id)

    active_users[user_id] = {
        'name': nickname,
        'room_id': room_id
    }
    room['participants'].add(user_id)

    # Emit participant update
    participant_names = [active_users[uid]['name'] for uid in room['participants'] if uid in active_users]
    current_app.socketio.emit('update_participants', {
        'participants': participant_names
    }, room=room_id)

    return redirect(url_for('main.chat'))

@main_bp.route("/join_room", methods=["POST"])
def join_room_post():
    room_id = request.form.get("room_id")
    email = request.form.get("username", "").strip().lower()

    if email not in email_to_user_info:
        flash("Email not recognized. Please use your university-registered email.")
        return redirect(url_for("main.index"))

    user_team = email_to_user_info[email]["team_id"]
    expected_room_id = team_to_room_id.get(user_team)

    if room_id != expected_room_id:
        flash("You are trying to join the wrong team room.")
        return redirect(url_for("main.index"))

    room = active_rooms.get(room_id)
    if not room:
        flash("Room not found.")
        return redirect(url_for("main.index"))

    if email not in room["participants"]:
        room["participants"].append(email)

    # Redirect to actual chat room or confirmation page
    return redirect(url_for("chat.room", room_id=room_id))
