from typing import List, Dict, Optional
import logging
import json
import time
from collections import deque
import threading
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
        self.active_queue_size = 20  # Keep last 20 messages as immediate context
        self.buffer_queue_size = 20  # Buffer 20 messages before DB write
        self.memory_queue_size = 5   # Keep last 5 long-term memories in memory
        self.memory_generation_threshold = self.buffer_queue_size  # Generate memory when buffer is full
        self.llm_cache = LLMCache(cache_dir="cache/memory")
        
        # Initialize queues
        self.conversations = {}  # Keep for compatibility, but use as queue storage
        self.queue_locks = {}  # Lock per channel
        
        # Background thread for periodic DB writes
        self.db_write_interval = 300  # 5 minutes
        self.last_db_writes = {}  # Track last write time per channel
        self.batch_write_thread = threading.Thread(target=self._periodic_batch_write, daemon=True)
        self.batch_write_thread.start()

    def _get_or_create_channel_queues(self, channel: str) -> Dict:
        """Get or create queues for a channel"""
        if channel not in self.conversations:
            self.queue_locks[channel] = threading.Lock()
            self.last_db_writes[channel] = time.time()
            self.conversations[channel] = {
                "active_queue": deque(maxlen=self.active_queue_size),
                "buffer_queue": deque(maxlen=self.buffer_queue_size),
                "memory_queue": deque(maxlen=self.memory_queue_size),  # Queue for recent memories
                "last_memory_ts": time.time(),
                "participants": set()
            }
            
            # Load initial messages and memories from DB
            try:
                # Load initial messages
                initial_messages = self._get_messages_from_history_table(channel)
                for msg in initial_messages:
                    self.conversations[channel]["active_queue"].append({
                        "role": msg.get('role', 'user'),
                        "content": msg['content'],
                        "user_id": msg['user_id'],
                        "ts": msg['ts'],
                        "name": self.db_manager.get_user_nickname(msg['user_id']) or msg['user_id']
                    })
                    
                # Load recent memories
                recent_memories = self._get_recent_memories(channel)
                self.conversations[channel]["memory_queue"].extend(recent_memories)
                
            except Exception as e:
                logger.error(f"Error loading initial data for channel {channel}: {str(e)}")
        
        return self.conversations[channel]

    def add_message(self, message: Message, user_profile_dict: Dict[str, str]) -> None:
        """Add a new message to memory"""
        channel = message.channel_name
        conv_data = self._get_or_create_channel_queues(channel)
        
        with self.queue_locks[channel]:
            # Create message dict
            msg_dict = {
                "role": message.role,
                "content": message.content,
                "user_id": message.user_id,
                "ts": message.ts,
                "name": user_profile_dict.get(message.user_id, message.user_id)
            }
            
            # Add to active queue
            conv_data["active_queue"].append(msg_dict)
            conv_data["participants"].add(msg_dict["name"])
            
            # If active queue is full, move oldest message to buffer
            if len(conv_data["active_queue"]) == self.active_queue_size:
                oldest_msg = list(conv_data["active_queue"])[0]
                conv_data["buffer_queue"].append(oldest_msg)
                
                # If buffer is full, generate memory and write to DB
                if len(conv_data["buffer_queue"]) >= self.memory_generation_threshold:
                    # Generate memory from buffer queue
                    self._generate_and_store_memory(conv_data, channel)
                    # Write buffer to DB
                    self._write_buffer_to_db(channel)
                # If enough time passed, just write to DB without memory generation
                elif time.time() - self.last_db_writes[channel] > self.db_write_interval:
                    self._write_buffer_to_db(channel)

    def get_context(self, channel: str) -> List[Dict]:
        """Get the current context for a channel"""
        conv_data = self._get_or_create_channel_queues(channel)
        
        with self.queue_locks[channel]:
            context = []
            
            # Add most recent long-term memory if available
            if conv_data["memory_queue"]:
                latest_memory = conv_data["memory_queue"][-1]
                context.append({
                    "role": "system",
                    "content": self._format_long_term_memory(latest_memory),
                    "ts": latest_memory.timestamp
                })
            
            # Add active queue messages
            context.extend(list(conv_data["active_queue"]))
            
            # Sort by timestamp
            context.sort(key=lambda x: x.get("ts", 0))
            
            return context

    def _generate_and_store_memory(self, conv_data: Dict, channel: str) -> None:
        """Generate and store long-term memory from buffer queue"""
        try:
            messages = list(conv_data["buffer_queue"])
            if not messages:
                return
                
            # Get previous memory if available
            previous_memory = None
            if conv_data["memory_queue"]:
                previous_memory = conv_data["memory_queue"][-1]
            
            # Generate memory text with previous memory context
            memory_text = self._generate_memory_text(messages, previous_memory)
            if not memory_text:
                return
            
            # Create new memory
            new_memory = LongTermMemory(
                timestamp=time.time(),
                summary=memory_text.get('summary', ''),
                insights=memory_text.get('insights', []),
                key_points=memory_text.get('key_points', []),
                participants=list(set(msg['user_id'] for msg in messages))
            )
            
            # Save to database
            memory_id = self.db_manager.save_long_term_memory(
                new_memory,
                channel,
                messages[0]['ts'],  # First message timestamp
                messages[-1]['ts']  # Last message timestamp
            )
            
            if memory_id:
                # Add to memory queue
                conv_data["memory_queue"].append(new_memory)
                conv_data["last_memory_ts"] = new_memory.timestamp
                logger.info(f"Generated and saved new long-term memory for channel {channel}")
            
        except Exception as e:
            logger.error(f"Error generating long-term memory: {str(e)}")

    def _generate_memory_text(self, messages: List[Dict], previous_memory: Optional[LongTermMemory] = None) -> Optional[Dict]:
        """Generate structured memory text from messages, incorporating previous memory"""
        try:
            # Convert messages to a readable format
            conversation_text = "\n".join([
                f"{msg.get('name', msg.get('user_id', 'Unknown'))}: {msg.get('content', '')}" 
                for msg in messages
            ])
            
            # Add previous memory context if available
            system_prompt = """Analyze the conversation and create a structured summary with the following format:
{
    "summary": "Brief overview of the conversation",
    "insights": ["Key insight 1", "Key insight 2", ...],
    "key_points": ["Important point 1", "Important point 2", ...],
    "participants": ["participant1", "participant2", ...]
}"""

            if previous_memory:
                system_prompt = f"""Previous memory summary:
{previous_memory.summary}

Previous key insights:
{chr(10).join(f'- {insight}' for insight in previous_memory.insights)}

Using this previous context, {system_prompt}"""
            
            # Generate structured memory using LLM
            response = self.llm_cache.generate_response(
                [
                    {"role": "system", "content": system_prompt},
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

    def _get_recent_memories(self, channel: str, limit: int = None) -> List[LongTermMemory]:
        """Get recent memories from database"""
        if limit is None:
            limit = self.memory_queue_size
            
        try:
            db_path = self.db_manager._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT id FROM long_term_memories
                WHERE channel_name = ?
                ORDER BY timestamp DESC
                LIMIT ?
            ''', (channel, limit))
            
            memory_ids = cursor.fetchall()
            memories = []
            
            for (memory_id,) in memory_ids:
                memory = self.db_manager.get_memory(memory_id)
                if memory:
                    memories.append(memory)
            
            return memories
            
        except Exception as e:
            logger.error(f"Error loading recent memories: {str(e)}")
            return []
        finally:
            cursor.close()
            conn.close()

    def _write_buffer_to_db(self, channel: str) -> None:
        """Write buffered messages to database in batch"""
        conv_data = self.conversations[channel]
        try:
            messages_to_write = list(conv_data["buffer_queue"])
            if not messages_to_write:
                return
                
            # Convert to Message objects
            db_messages = []
            for msg in messages_to_write:
                db_messages.append(Message(
                    user_id=msg["user_id"],
                    channel_name=channel,
                    content=msg["content"],
                    ts=msg["ts"],
                    role=msg["role"]
                ))
            
            # Batch write to DB
            self._batch_save_messages(db_messages)
            
            # Clear buffer after successful write
            conv_data["buffer_queue"].clear()
            self.last_db_writes[channel] = time.time()
            
        except Exception as e:
            logger.error(f"Error in batch DB write for channel {channel}: {str(e)}")

    def _batch_save_messages(self, messages: List[Message]) -> None:
        """Save multiple messages to database in a single transaction"""
        try:
            db_path = self.db_manager._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                cursor.execute('BEGIN IMMEDIATE')
                
                for message in messages:
                    cursor.execute('''
                        INSERT INTO history (
                            user_id, channel_name, content, ts, type, role
                        ) VALUES (?, ?, ?, ?, ?, ?)
                    ''', (
                        message.user_id,
                        message.channel_name,
                        message.content,
                        message.ts,
                        getattr(message, 'type', 'chat'),
                        message.role
                    ))
                
                conn.commit()
                
            except Exception as e:
                conn.rollback()
                logger.error(f"Error in batch message save: {str(e)}")
                raise
            finally:
                cursor.close()
                conn.close()
                
        except Exception as e:
            logger.error(f"Database error in batch save: {str(e)}")

    def _periodic_batch_write(self) -> None:
        """Background thread for periodic DB writes"""
        while True:
            time.sleep(self.db_write_interval)
            for channel in list(self.conversations.keys()):
                if channel in self.queue_locks:
                    with self.queue_locks[channel]:
                        if self.conversations[channel]["buffer_queue"]:
                            self._write_buffer_to_db(channel)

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
            ''', (channel_name, self.active_queue_size))
            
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
    
    def _format_long_term_memory(self, memory: LongTermMemory) -> str:
        """Format long-term memory for context"""
        return f"""Previous conversation summary:
{memory.summary}

Key insights:
{chr(10).join(f'- {insight}' for insight in memory.insights)}

Key points:
{chr(10).join(f'- {point}' for point in memory.key_points)}

Participants: {', '.join(memory.participants)}"""

    def force_write_to_db(self, channel: str = None) -> None:
        """Force write all buffered messages to database
        
        Args:
            channel (str, optional): Specific channel to write. If None, writes all channels.
        """
        try:
            if channel:
                if channel in self.conversations and channel in self.queue_locks:
                    with self.queue_locks[channel]:
                        self._write_buffer_to_db(channel)
            else:
                # Write all channels
                for chan in list(self.conversations.keys()):
                    if chan in self.queue_locks:
                        with self.queue_locks[chan]:
                            self._write_buffer_to_db(chan)
                            
        except Exception as e:
            logger.error(f"Error in force_write_to_db: {str(e)}") 