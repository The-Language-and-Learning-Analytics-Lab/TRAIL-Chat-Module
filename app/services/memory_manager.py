from typing import List, Dict, Optional
import logging
import json
import time
from ..models.models import Message, BotConfig
from ..models.memory_models import LongTermMemory, ConversationMemory
from ..utils.llm_cache import LLMCache
from ..services.database_manager import DatabaseManager
import sqlite3
import threading

logger = logging.getLogger(__name__)

class MemoryManager:
    def __init__(self, config: BotConfig):
        self.config = config
        self.channel_queues = {}  # channel_name -> {"message_queue": [], "memory_queue": []}
        self.queue_locks = {}  # channel_name -> threading.Lock()
        self.db_manager = config.db_manager if hasattr(config, 'db_manager') else None
        self.conversations = {}
        self.short_term_limit = 20  # Keep last 20 messages
        self.memory_threshold = 10   # Generate long-term memory every 10 messages
        self.llm_cache = LLMCache(cache_dir="cache/memory")
        
    def _get_or_create_channel_queues(self, channel_name: str) -> Dict:
        """Get or create message and memory queues for a channel"""
        if channel_name not in self.channel_queues:
            self.channel_queues[channel_name] = {
                "message_queue": [],
                "memory_queue": []
            }
            self.queue_locks[channel_name] = threading.Lock()
        return self.channel_queues[channel_name]

    def get_recent_context(self, channel_name: str, limit: int = 10) -> List[Dict]:
        """Get recent conversation context for a channel"""
        try:
            # Get messages from memory queues
            conv_data = self._get_or_create_channel_queues(channel_name)
            recent_messages = []
            
            with self.queue_locks[channel_name]:
                # Get recent messages from queue
                recent_messages = list(conv_data["message_queue"])[-limit:]
            
            # Get additional messages from database if needed
            if len(recent_messages) < limit and self.db_manager:
                try:
                    # Get messages from history table
                    history_messages = self._get_messages_from_history_table(channel_name)
                    # Get messages from messages table
                    options = {
                        "channel_name": channel_name,
                        "limit": limit - len(recent_messages)
                    }
                    db_messages = self.db_manager.get_history(options)
                    
                    # Process messages to ensure AI responses are properly formatted
                    for msg in history_messages + db_messages:
                        # Check if this is an AI response
                        if msg.get('user_id') == 'assistant' or msg.get('role') == 'assistant':
                            msg['user'] = 'AI'  # Ensure user field is set for AI
                            msg['name'] = 'AI'  # Ensure name field is set for AI
                            msg['role'] = 'assistant'  # Ensure role is set correctly
                    
                    # Combine and sort all messages
                    all_messages = recent_messages + history_messages + db_messages
                    all_messages.sort(key=lambda x: x['ts'])
                    recent_messages = all_messages[-limit:]
                except Exception as e:
                    logger.error(f"Error getting messages from database: {str(e)}")
            
            return recent_messages
            
        except Exception as e:
            logger.error(f"Error getting recent context: {str(e)}")
            return []

    def _get_messages_from_history_table(self, channel_name: str) -> List[Dict]:
        """Get messages from the history table"""
        if not self.db_manager:
            return []
        try:
            return self.db_manager.get_channel_history(channel_name)
        except Exception as e:
            logger.error(f"Error getting messages from history table: {str(e)}")
            return []

    def get_context(self, channel_name: str) -> Dict:
        """Get full context for a channel including messages and memories"""
        try:
            # Get recent messages
            recent_messages = self.get_recent_context(channel_name)
            
            # Get memories
            conv_data = self._get_or_create_channel_queues(channel_name)
            memories = []
            with self.queue_locks[channel_name]:
                memories = list(conv_data["memory_queue"])
            
            return {
                "messages": recent_messages,
                "memories": memories
            }
        except Exception as e:
            logger.error(f"Error getting context: {str(e)}")
            return {"messages": [], "memories": []}

    def add_message(self, room_name: str, message: Message) -> Dict:
        """Add a message to the room's memory"""
        try:
            # Convert Message object to dictionary if needed
            if hasattr(message, 'to_dict'):
                message_dict = message.to_dict()
            elif hasattr(message, '__dict__'):
                message_dict = {
                    'role': str(getattr(message, 'role', 'user')),
                    'content': str(getattr(message, 'content', '')),
                    'user_id': str(getattr(message, 'user_id', '')),
                    'ts': float(getattr(message, 'ts', time.time())),
                    'type': str(getattr(message, 'type', 'message')),
                    'name': str(getattr(message, 'user_id', ''))
                }
            elif isinstance(message, dict):
                message_dict = {
                    'role': str(message.get('role', 'user')),
                    'content': str(message.get('content', '')),
                    'user_id': str(message.get('user_id', '')),
                    'ts': float(message.get('ts', time.time())),
                    'type': str(message.get('type', 'message')),
                    'name': str(message.get('name', message.get('user_id', '')))
                }
            else:
                raise ValueError(f"Unsupported message type: {type(message)}")

            # Ensure all values are hashable
            for key, value in message_dict.items():
                if not isinstance(value, (str, float, int)):
                    message_dict[key] = str(value)

            # Add to message queue using channel_queues
            conv_data = self._get_or_create_channel_queues(room_name)
            with self.queue_locks[room_name]:
                conv_data["message_queue"].append(message_dict)
                # Keep only last 100 messages
                if len(conv_data["message_queue"]) > 100:
                    conv_data["message_queue"] = conv_data["message_queue"][-100:]
            
            return message_dict
            
        except Exception as e:
            logger.error(f"Error adding message: {str(e)}")
            logger.error(f"Message type: {type(message)}")
            logger.error(f"Message content: {message}")
            # Return a safe default message
            return {
                'role': 'user',
                'content': '',
                'user_id': '',
                'ts': time.time(),
                'type': 'message',
                'name': ''
            }

    def add_memory(self, channel_name: str, memory: Dict) -> None:
        """Add a memory to the channel's queue"""
        try:
            conv_data = self._get_or_create_channel_queues(channel_name)
            with self.queue_locks[channel_name]:
                conv_data["memory_queue"].append(memory)
                # Keep only the last 50 memories
                if len(conv_data["memory_queue"]) > 50:
                    conv_data["memory_queue"] = conv_data["memory_queue"][-50:]
        except Exception as e:
            logger.error(f"Error adding memory: {str(e)}")

    def save_all_queues(self, channel_name: str) -> None:
        """Save all queues to the database"""
        if not self.db_manager:
            return
        try:
            conv_data = self._get_or_create_channel_queues(channel_name)
            with self.queue_locks[channel_name]:
                # Save messages
                for message in conv_data["message_queue"]:
                    self.db_manager.save_message(message)
                # Save memories
                for memory in conv_data["memory_queue"]:
                    self.db_manager.save_memory(memory)
        except Exception as e:
            logger.error(f"Error saving queues: {str(e)}")
    
    def _load_conversation(self, channel_name: str) -> Dict:
        """Load conversation history for a channel from both history and messages tables"""
        conversation = {
            "messages": [],
            "long_term_memories": [],  # Initialize empty long term memories
            "last_memory_ts": time.time(),  # Initialize last memory timestamp
            "participants": set()  # Track unique participants
        }
        
        try:
            message_timestamps = set()  # Track unique message timestamps
            
            # First try to get messages from history table
            history_messages = self._get_messages_from_history_table(channel_name)
            
            if history_messages:
                logger.info(f"Loaded {len(history_messages)} messages from history table for channel {channel_name}")
                
                # Add messages from history table
                for msg in history_messages:
                    if msg['ts'] not in message_timestamps:
                        user_name = self.db_manager.get_user_nickname(msg['user_id']) or msg['user_id']
                        conversation["messages"].append({
                            "role": msg.get('role', 'user'),
                            "content": msg['content'],
                            "user_id": msg['user_id'],
                            "ts": msg['ts'],
                            "name": user_name,
                            "source": "history"
                        })
                        conversation["participants"].add(user_name)
                        message_timestamps.add(msg['ts'])
            
            # Then get any additional messages from messages table
            try:
                options = {
                    "channel_name": channel_name,
                    "limit": None  # No limit to ensure we get all messages
                }
                messages = self.db_manager.get_history(options)
                
                if messages:
                    logger.info(f"Loaded {len(messages)} messages from messages table for channel {channel_name}")
                    
                    # Add messages from messages table, avoiding duplicates
                    for msg in messages:
                        if msg['ts'] not in message_timestamps:
                            user_name = self.db_manager.get_user_nickname(msg['user_id']) or msg['user_id']
                            conversation["messages"].append({
                                "role": msg.get('role', 'user'),
                                "content": msg['content'],
                                "user_id": msg['user_id'],
                                "ts": msg['ts'],
                                "name": user_name,
                                "source": "messages"
                            })
                            conversation["participants"].add(user_name)
                            message_timestamps.add(msg['ts'])
            except Exception as msg_error:
                logger.error(f"Error loading from messages table: {str(msg_error)}")
            
            # Sort all messages by timestamp
            conversation["messages"].sort(key=lambda x: x['ts'])
            
            # Try to generate long-term memory if we have messages
            if conversation["messages"]:
                try:
                    memory_id = self._generate_long_term_memory(conversation, channel_name)
                    if memory_id:
                        # Add the memory to the conversation
                        memory = self.db_manager.get_memory(memory_id)
                        if memory:
                            conversation["long_term_memories"].append(self._format_long_term_memory(memory))
                            conversation["last_memory_ts"] = memory.timestamp
                except Exception as mem_error:
                    logger.error(f"Error generating long-term memory: {str(mem_error)}")
            
            logger.info(f"Total loaded: {len(conversation['messages'])} messages for channel {channel_name}")
            
        except Exception as e:
            logger.error(f"Error loading conversation for channel {channel_name}: {str(e)}")
            # Ensure we return a valid conversation structure even on error
            if "messages" not in conversation:
                conversation["messages"] = []
            if "long_term_memories" not in conversation:
                conversation["long_term_memories"] = []
            if "last_memory_ts" not in conversation:
                conversation["last_memory_ts"] = time.time()
            if "participants" not in conversation:
                conversation["participants"] = set()
        
        # Convert participants set to list before returning
        conversation["participants"] = list(conversation["participants"])
        return conversation
    
    def _generate_long_term_memory(self, conv_memory: Dict, channel_name: str) -> Optional[int]:
        """Generate a long-term memory from the conversation memory"""
        # Extract messages from conversation memory
        messages = conv_memory.get("messages", []) if isinstance(conv_memory, dict) else conv_memory
        
        if not messages:
            logger.warning("No messages to generate memory from")
            return None
        
        try:
            # Get timestamps from first and last messages
            first_msg = messages[0]
            last_msg = messages[-1]
            
            # Generate memory text
            memory_text = self._generate_memory_text(messages)
            if not memory_text:
                logger.error("Failed to generate memory text")
                return None
            
            # Create and return the memory
            memory = LongTermMemory(
                timestamp=last_msg['ts'],
                summary=memory_text.get('summary', ''),
                insights=memory_text.get('insights', []),
                key_points=memory_text.get('key_points', []),
                participants=list(set(msg['user_id'] for msg in messages))
            )
            
            # Save to database
            memory_id = self.db_manager.save_long_term_memory(
                memory, 
                channel_name,
                first_msg['ts'],
                last_msg['ts']
            )
            
            if memory_id:
                # Format and store the memory in the long_term_memories list
                if isinstance(conv_memory, dict) and "long_term_memories" in conv_memory:
                    conv_memory["long_term_memories"].append(self._format_long_term_memory(memory))
                logger.info(f"Generated and saved long-term memory for channel {channel_name}")
            
            return memory_id
            
        except Exception as e:
            logger.error(f"Error generating long-term memory: {str(e)}", exc_info=True)
            return None
    
    def _format_long_term_memory(self, memory: LongTermMemory) -> str:
        """Format long-term memory for context"""
        return f"""Previous conversation summary:
{memory.summary}

Key insights:
{chr(10).join(f'- {insight}' for insight in memory.insights)}

Key points:
{chr(10).join(f'- {point}' for point in memory.key_points)}

Participants: {', '.join(memory.participants)}"""

    def _generate_memory_text(self, messages: List[Dict]) -> Optional[Dict]:
        """Generate structured memory text from messages"""
        try:
            # Convert messages to a readable format
            conversation_text = "\n".join([
                f"{msg.get('name', msg.get('user_id', 'Unknown'))}: {msg.get('content', '')}" 
                for msg in messages
            ])
            
            # Generate structured memory using LLM
            response = self.llm_cache.generate_response(
                [
                    {
                        "role": "system", 
                        "content": """Analyze the conversation and create a structured summary with the following format:
{
    "summary": "Brief overview of the conversation",
    "insights": ["Key insight 1", "Key insight 2", ...],
    "key_points": ["Important point 1", "Important point 2", ...],
    "participants": ["participant1", "participant2", ...]
}"""
                    },
                    {"role": "user", "content": f"Here is the conversation:\n{conversation_text}"}
                ],
                cache_type="long_term_memory"
            )
            
            if not response:
                logger.error("Failed to generate memory from conversation")
                return None
            
            try:
                # Parse JSON response
                memory_dict = json.loads(response)
                return memory_dict
            except json.JSONDecodeError:
                logger.error("Failed to parse memory response as JSON")
                return None
            
        except Exception as e:
            logger.error(f"Error generating memory text: {str(e)}", exc_info=True)
            return None 