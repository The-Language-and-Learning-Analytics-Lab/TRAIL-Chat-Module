from typing import List, Dict, Optional
import logging
import json
import time
from ..models.models import Message, BotConfig
from ..models.memory_models import LongTermMemory, ConversationMemory
from ..utils.llm_cache import LLMCache
from ..services.database_manager import DatabaseManager
import sqlite3

logger = logging.getLogger(__name__)

class MemoryManager:
    def __init__(self, config: BotConfig):
        self.config = config
        self.db_manager = DatabaseManager(config)
        self.conversations = {}
        self.short_term_limit = 20  # Keep last 20 messages
        self.memory_threshold = 10   # Generate long-term memory every 10 messages
        self.llm_cache = LLMCache(cache_dir="cache/memory")
        
    def add_message(self, message: Message, user_profile_dict: Dict[str, str]) -> None:
        """Add a new message to memory"""
        channel = message.channel_name
        
        # Initialize conversation memory if needed
        if channel not in self.conversations:
            # Load previous messages from the database
            self.conversations[channel] = self._load_conversation(channel)
            logger.info(f"Initialized conversation for channel {channel} with {len(self.conversations[channel]['messages'])} messages")
        
        conv_memory = self.conversations[channel]
        
        # Add message to short-term memory
        msg_dict = {
            "role": message.role,
            "content": message.content,
            "user_id": message.user_id,
            "ts": message.ts,
            "name": user_profile_dict.get(message.user_id, message.user_id)
        }
        conv_memory["messages"].append(msg_dict)
        
        # Trim short-term memory if needed
        if len(conv_memory["messages"]) > self.short_term_limit:
            conv_memory["messages"] = conv_memory["messages"][-self.short_term_limit:]
        
        # Generate long-term memory if threshold reached and we have messages
        if len(conv_memory["messages"]) >= self.memory_threshold:
            if self._generate_long_term_memory(conv_memory, channel):
                conv_memory["messages"] = []  # Only clear if memory was generated successfully
    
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
    
    def _get_messages_from_history_table(self, channel_name: str) -> List[Dict]:
        """Query messages directly from the history table
        
        Args:
            channel_name (str): Channel/room name to query
            
        Returns:
            List[Dict]: Messages from the history table
        """
        messages = []
        try:
            db_path = self.db_manager._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Query the most recent messages directly from the database
            cursor.execute('''
                SELECT user_id, channel_name, content, ts, role 
                FROM history 
                WHERE channel_name = ? 
                ORDER BY ts DESC 
                LIMIT ?
            ''', (channel_name, self.short_term_limit))
            
            rows = cursor.fetchall()
            
            for row in rows:
                messages.append({
                    'user_id': row[0],
                    'channel_name': row[1],
                    'content': row[2],
                    'ts': row[3],
                    'role': row[4]
                })
            
            cursor.close()
            conn.close()
        except Exception as e:
            logger.error(f"Error querying history table: {str(e)}")
        
        return messages
    
    def get_context(self, channel: str) -> List[Dict]:
        """Get the current context for a channel, including messages and memories"""
        try:
            # Load conversation memory
            conv_memory = self._load_conversation(channel)
            context = []
            
            # Add long-term memories if available
            if conv_memory.get("long_term_memories"):
                for memory in conv_memory["long_term_memories"]:
                    # memory is already a formatted string from _format_long_term_memory
                    context.append({
                        "role": "system",
                        "content": memory,  # memory is already a string
                        "ts": conv_memory.get("last_memory_ts", time.time())
                    })
            
            # Add recent messages
            if conv_memory.get("messages"):
                context.extend(conv_memory["messages"])
            
            # Sort all context by timestamp
            context.sort(key=lambda x: x.get("ts", 0))
            
            return context
            
        except Exception as e:
            logger.error(f"Error getting context for channel {channel}: {str(e)}")
            # Return empty context on error - response generator will handle system prompt
            return []
    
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