from flask import Blueprint, jsonify, session
from app.state import active_rooms, active_users
from typing import List, Dict, Any, Optional
from ..routes.experiment import get_experiment_manager
import logging
import time

logger = logging.getLogger(__name__)

api_bp = Blueprint('api', __name__)

@api_bp.route('/rooms/<room_id>/messages')
def get_room_messages(room_id: str) -> List[Dict[str, Any]]:
    """
    Get messages for a specific chat room
    ---
    tags:
      - messages
    parameters:
      - name: room_id
        in: path
        type: string
        required: true
        description: The unique identifier of the chat room
    responses:
      200:
        description: List of messages in the room
        schema:
          type: array
          items:
            type: object
            properties:
              user_id:
                type: string
                description: The name of the message sender
              content:
                type: string
                description: The message content
              role:
                type: string
                description: The role of the sender ('user', 'assistant', or 'system')
                enum: [user, assistant, system]
        examples:
          application/json:
            - user_id: "John"
              content: "Hello everyone!"
              role: "user"
            - user_id: "AI Teammate"
              content: "Hi John! How can I help you today?"
              role: "assistant"
      404:
        description: Room not found
        schema:
          type: array
          items: {}
    """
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
            user_name = None
            if room['pipeline'] and room['pipeline'].db_manager:
                # Try to get nickname from database first
                nickname = room['pipeline'].db_manager.get_user_nickname(msg['user_id'])
                if nickname:
                    user_name = nickname
                # If no nickname in database, try experiment data
                elif msg['user_id'] in active_users:
                    user_name = active_users[msg['user_id']]['name']
            
            # Special names for system and AI
            if msg['user_id'] == 'system':
                user_name = 'System'
            elif msg.get('role') == 'assistant':
                # Get AI nickname from database first
                nickname = room['pipeline'].db_manager.get_user_nickname('assistant')
                if not nickname:
                    # Fallback to experiment data
                    try:
                        experiment_manager = get_experiment_manager()
                        team_id = session.get('team_id')
                        if team_id in experiment_manager.experiment_data['teams']:
                            team_data = experiment_manager.experiment_data['teams'][team_id]
                            if 'nicknames' in team_data and len(team_data['nicknames']) > 0:
                                nickname = team_data['nicknames'][-1]
                    except Exception as e:
                        logger.error(f"Error getting AI nickname: {str(e)}")
                user_name = nickname if nickname else 'AI Assistant'  # Consistent fallback name
            
            # If still no user_name, use a default
            if not user_name:
                user_name = msg['user_id']
                
            valid_messages.append({
                'user': user_name,  # Use nickname for display
                'user_id': msg['user_id'],  # Keep original user_id for reference
                'content': msg['content'],
                'role': msg.get('role', 'user'),
                'timestamp': msg.get('ts', time.time())
            })
        
        return jsonify(valid_messages)
    
    # Fallback to in-memory messages if no database results
    valid_messages = []
    for msg in room['messages']:
        if 'user' in msg and msg['user'] and 'text' in msg and msg['text']:
            # Get nickname from database if possible
            user_name = msg['user']
            if room['pipeline'] and room['pipeline'].db_manager:
                nickname = room['pipeline'].db_manager.get_user_nickname(msg['user_id'])
                if nickname:
                    user_name = nickname
            
            # Convert to API format
            valid_messages.append({
                'user': user_name,
                'user_id': msg.get('user_id', msg['user']),
                'content': msg['text'],
                'role': 'user' if msg['user'] != 'AI Teammate' and msg['user'] != 'System' else 
                       ('assistant' if msg['user'] == 'AI Teammate' else 'system'),
                'timestamp': msg.get('timestamp', time.time())
            })
    
    return jsonify(valid_messages)
