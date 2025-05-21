"""Utility functions for managing user information cache."""

from typing import Dict, Any, Optional
import logging

logger = logging.getLogger(__name__)

def get_user_info(room_dict: Dict[str, Any], user_id: str) -> Dict[str, str]:
    """Get user information from room cache or return default.
    
    Args:
        room_dict (Dict[str, Any]): Room dictionary
        user_id (str): User ID to look up
        
    Returns:
        Dict[str, str]: User information dictionary with nickname and email
    """
    return room_dict.get('user_info', {}).get(user_id, {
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
    if 'user_info' not in room_dict:
        room_dict['user_info'] = {}
    room_dict['user_info'][user_id] = {
        'nickname': nickname,
        'email': email
    }
    logger.debug(f"Updated user info for {user_id} in room {room_dict.get('name', 'unknown')}")

def set_ai_nickname(room_dict: Dict[str, Any], nickname: str) -> None:
    """Set the AI nickname for a room.
    
    Args:
        room_dict (Dict[str, Any]): Room dictionary
        nickname (str): AI nickname to set
    """
    room_dict['ai_nickname'] = nickname
    # Also add to user info cache
    update_user_info(room_dict, 'assistant', nickname, 'assistant')
    logger.debug(f"Set AI nickname to {nickname} in room {room_dict.get('name', 'unknown')}")

def get_ai_nickname(room_dict: Dict[str, Any]) -> Optional[str]:
    """Get the AI nickname for a room.
    
    Args:
        room_dict (Dict[str, Any]): Room dictionary
        
    Returns:
        Optional[str]: AI nickname if set, None otherwise
    """
    return room_dict.get('ai_nickname') 