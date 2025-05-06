from flask import Blueprint, jsonify
from app.state import active_rooms, active_users
from typing import List, Dict, Any, Optional
from app.models.user import User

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
            user_name = "AI"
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