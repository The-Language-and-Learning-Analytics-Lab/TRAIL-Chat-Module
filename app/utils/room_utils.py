"""Utility functions for managing chat rooms."""

from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

def create_room_dict(room_name: str, pipeline: Optional[Any] = None) -> Dict[str, Any]:
    """Create a dictionary containing room information.
    
    Args:
        room_name (str): Name of the room
        pipeline (Optional[Any]): Pipeline instance for message processing
        
    Returns:
        Dict[str, Any]: Dictionary containing room information
    """
    room_dict = {
        'name': room_name,
        'participants': set(),  # Set to store participant emails
        'pipeline': pipeline,  # Pipeline instance for message processing
        'created_at': None,  # Will be set when first participant joins
        'last_activity': None,  # Will be updated with each message
        'user_info': {},  # Cache of user information {user_id: {'nickname': str, 'email': str}}
        'ai_nickname': None  # Store AI nickname for treatment rooms
    }
    
    logger.info(f"Created room dictionary for {room_name}")
    return room_dict

def get_user_info(room_dict: Dict[str, Any], user_id: str) -> Dict[str, str]:
    """Get user information from room cache or return default.
    
    Args:
        room_dict (Dict[str, Any]): Room dictionary
        user_id (str): User ID to look up
        
    Returns:
        Dict[str, str]: User information dictionary with nickname and email
    """
    return room_dict['user_info'].get(user_id, {
        'nickname': user_id,
        'email': user_id
    })

def update_user_info(room_dict: Dict[str, Any], user_id: str, nickname: str, email: str) -> None:
    """Update user information in room cache.
    
    Args:
        room_dict (Dict[str, Any]): Room dictionary
        user_id (str): User ID to update
        nickname (str): User's nickname
        email (str): User's email
    """
    room_dict['user_info'][user_id] = {
        'nickname': nickname,
        'email': email
    }
    logger.debug(f"Updated user info for {user_id} in room {room_dict['name']}")

def set_ai_nickname(room_dict: Dict[str, Any], nickname: str) -> None:
    """Set the AI nickname for a room.
    
    Args:
        room_dict (Dict[str, Any]): Room dictionary
        nickname (str): AI nickname to set
    """
    room_dict['ai_nickname'] = nickname
    # Also add to user info cache
    room_dict['user_info']['assistant'] = {
        'nickname': nickname,
        'email': 'assistant'
    }
    logger.debug(f"Set AI nickname to {nickname} in room {room_dict['name']}")

def get_ai_nickname(room_dict: Dict[str, Any]) -> Optional[str]:
    """Get the AI nickname for a room.
    
    Args:
        room_dict (Dict[str, Any]): Room dictionary
        
    Returns:
        Optional[str]: AI nickname if set, None otherwise
    """
    return room_dict['ai_nickname'] 