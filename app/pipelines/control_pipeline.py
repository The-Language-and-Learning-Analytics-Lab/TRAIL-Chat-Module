import logging
from typing import Dict, Optional, Union
from ..models.models import Message
from ..models.web_config import WebBotConfig
from ..pipelines.pipeline_base import BasePipeline
from ..services.database_manager import DatabaseManager
from ..services.memory_manager import MemoryManager
import time

logger = logging.getLogger(__name__)

class ControlPipeline(BasePipeline):
    """Pipeline for control condition teams (no AI teammate)"""
    
    def __init__(self, config: WebBotConfig, room_name: str = None, task: str = None):
        """Initialize the control pipeline with config and optional room name and task
        
        Args:
            config (WebBotConfig): Configuration for the web bot
            room_name (str, optional): Name of the chat room. Defaults to None.
            task (str, optional): Task description for the team. Defaults to None.
        """
        self.config = config  # Store config directly
        self.room_name = room_name
        
        # Initialize database manager
        self.db_manager = DatabaseManager(config)
        
        # Initialize memory manager
        self.memory_manager = MemoryManager(self.db_manager)
        
        # Load task for this room
        if room_name:
            saved_task = self.db_manager.load_task(room_name)
            self.task = task if task is not None else saved_task
            # Save task if it's new or different
            if task and task != saved_task:
                self.db_manager.save_task(room_name, task)
        else:
            self.task = task
            
        logger.info(f"Initialized control pipeline for room {room_name}")
    
    def _create_message(self, message_data: Dict) -> Message:
        """Create a Message object from web message data"""
        timestamp = message_data.get('ts', time.time())
        if isinstance(timestamp, str):
            try:
                timestamp = float(timestamp)
            except ValueError:
                timestamp = time.time()
                
        return Message(
            user_id=message_data.get('user', 'web_user'),
            channel_name=self.room_name if self.room_name else message_data.get('room_id', 'web'),
            content=message_data['text'],
            ts=timestamp,
            type='chat',
            role="user"
        )
    
    def process_message(self, message_data: Union[Dict, Message], user_profile_dict: Dict[str, str]) -> Optional[str]:
        """Process a message for control condition (no AI response)
        
        Args:
            message_data (Union[Dict, Message]): Either a dictionary with message data or a Message object
            user_profile_dict (Dict[str, str]): Dictionary with user profile information
            
        Returns:
            Optional[str]: Always returns None since control condition has no AI responses
        """
        try:
            # Create Message object if needed
            if isinstance(message_data, Message):
                message = message_data
            else:
                message = self._create_message(message_data)
            
            # Set channel_name to room_name for consistency
            channel_name = self.room_name if self.room_name else message.channel_name
            
            # Update message channel name for consistency if needed
            if message.channel_name != channel_name:
                logger.info(f"Updating message channel from {message.channel_name} to {channel_name}")
                message.channel_name = channel_name
            
            # Save message to database
            try:
                logger.info(f"Saving message to database - Channel: {message.channel_name}, User: {message.user_id}, Content: {message.content[:50]}...")
                self.db_manager.save_message(message)
                logger.info("Message saved successfully")
            except Exception as e:
                logger.error(f"Error saving message to database: {str(e)}")
                raise
            
            # Add to memory
            try:
                logger.info(f"Adding message to memory manager")
                self.memory_manager.add_message(message, user_profile_dict)
                logger.info("Message added to memory")
            except Exception as e:
                logger.error(f"Error adding message to memory: {str(e)}")
                raise
            
            # Save context history
            try:
                context = self.memory_manager.get_context(channel_name)
                self.db_manager.save_context_history(
                    message=message,
                    context=context,
                    response=None,
                    response_type="control_condition"
                )
                logger.info("Context history saved")
            except Exception as e:
                logger.error(f"Error saving context history: {str(e)}")
                # Don't raise here as context history is not critical
            
            return None  # Control condition has no AI responses
            
        except Exception as e:
            logger.error(f"Error in control pipeline: {str(e)}", exc_info=True)
            return None 