"""Utility functions for managing chat rooms."""

from typing import Dict, Any, Optional
from ..pipelines.pipeline_base import BasePipeline
import logging

logger = logging.getLogger(__name__)

def create_room_dict(room_name: str, pipeline: Optional[BasePipeline] = None) -> Dict[str, Any]:
    """Create a dictionary containing room information.
    
    Args:
        room_name (str): Name of the room
        pipeline (Optional[BasePipeline]): Pipeline instance for message processing
        
    Returns:
        Dict[str, Any]: Dictionary containing room information
    """
    room_dict = {
        'name': room_name,
        'participants': set(),  # Set to store participant emails
        'pipeline': pipeline,  # Pipeline instance for message processing
        'created_at': None,  # Will be set when first participant joins
        'last_activity': None  # Will be updated with each message
    }
    
    logger.info(f"Created room dictionary for {room_name}")
    return room_dict 