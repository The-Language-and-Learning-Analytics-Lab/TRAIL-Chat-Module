import logging
from typing import Dict, Optional, Union
from ..models.models import Message
from ..models.web_config import WebBotConfig
from ..pipelines.pipeline_base import BasePipeline
from ..services.database_manager import DatabaseManager
from ..services.memory_manager import MemoryManager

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
        super().__init__(config)
        self.room_name = room_name
        
        # Initialize database manager
        self.db_manager = DatabaseManager(config)
        
        # Load task for this room
        if room_name:
            saved_task = self.db_manager.load_task(room_name)
            self.task = task if task is not None else saved_task
            # Save task if it's new or different
            if task and task != saved_task:
                self.db_manager.save_task(room_name, task)
        else:
            self.task = task
    
    def _create_message(self, message_data: Dict) -> Message:
        """Create a Message object from web message data"""
        return Message(
            user_id=message_data.get('user', 'web_user'),
            channel_name=self.room_name if self.room_name else message_data.get('room_id', 'web'),
            content=message_data['text'],
            ts=message_data.get('ts', 0),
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
            
            # Save message to database
            self.db_manager.save_message(message)
            
            # Add to memory
            self.memory_manager.add_message(message, user_profile_dict)
            
            # Save context history
            context = self.memory_manager.get_context(channel_name)
            self.db_manager.save_context_history(
                message=message,
                context=context,
                response=None,
                response_type="control_condition"
            )
            
            return None  # Control condition has no AI responses
            
        except Exception as e:
            logger.error(f"Error in control pipeline: {str(e)}", exc_info=True)
            return None 