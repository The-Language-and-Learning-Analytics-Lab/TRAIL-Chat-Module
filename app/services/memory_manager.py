from typing import List, Dict, Optional
import logging
import json
import time
from collections import deque
import gevent
from gevent.lock import BoundedSemaphore
from gevent.event import Event
from ..models.models import Message, BotConfig
from ..models.memory_models import LongTermMemory, ConversationMemory
from ..utils.llm_cache import LLMCache
from ..services.database_manager import DatabaseManager
from ..utils.user_cache import get_user_info
import sqlite3

logger = logging.getLogger(__name__)

class MemoryManager:
    def __init__(self, config: BotConfig):
        self.config = config
        self.db_manager = DatabaseManager(config)
        self.message_queue_size = 20  # Keep 20 messages in memory
        self.active_queue_size = 10   # Size for loading historical messages
        self.flush_threshold = 10     # Flush oldest 10 messages when queue is full
        self.memory_queue_size = 2    # Keep last 2 long-term memories in memory
        self.memory_generation_threshold = self.flush_threshold  # Generate memory when flushing
        self.llm_cache = LLMCache(cache_dir="cache/memory")
        
        # Initialize queues
        self.conversations = {}  # Keep for compatibility, but use as queue storage
        self.queue_locks = {}  # Lock per channel
        
        # Background task for periodic DB writes
        self.db_write_interval = 150  # 2.5 minutes
        self.last_db_writes = {}  # Track last write time per channel
        self._stop_event = Event()  # Event for stopping background task
        self._spawn_background_task()

    def _spawn_background_task(self):
        """Spawn background task using gevent"""
        def periodic_task():
            while not self._stop_event.is_set():
                try:
                    self._periodic_batch_write()
                except Exception as e:
                    logger.error(f"Error in periodic batch write: {str(e)}")
                finally:
                    gevent.sleep(self.db_write_interval)  # Use gevent.sleep directly
        
        # Spawn the task using gevent
        gevent.spawn(periodic_task)

    def _get_or_create_channel_queues(self, channel: str) -> Dict:
        """Get or create queues for a channel"""
        if channel not in self.conversations:
            self.queue_locks[channel] = BoundedSemaphore(1)  # Use BoundedSemaphore instead of Lock
            self.last_db_writes[channel] = time.time()
            self.conversations[channel] = {
                "message_queue": deque(maxlen=self.message_queue_size),
                "memory_queue": deque(maxlen=self.memory_queue_size),  # Queue for recent memories
                "last_memory_ts": time.time(),
                "participants": set()
            }
            
            # Load initial messages and memories from DB
            try:
                # Load initial messages
                initial_messages = self._get_messages_from_history_table(channel)
                for msg in initial_messages:
                    # Get user info from room cache if available
                    from ..state import active_rooms
                    room = active_rooms.get(channel)
                    if room:
                        user_info = get_user_info(room, msg['user_id'])
                        name = user_info['nickname']
                    else:
                        name = self.db_manager.get_user_nickname(msg['user_id']) or msg['user_id']
                    
                    self.conversations[channel]["message_queue"].append({
                        "role": msg.get('role', 'user'),
                        "content": msg['content'],
                        "user_id": msg['user_id'],
                        "ts": msg['ts'],
                        "name": name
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
            # Get user info from room cache if available
            from ..state import active_rooms
            room = active_rooms.get(channel)
            if room:
                user_info = get_user_info(room, message.user_id)
                name = user_info['nickname']
            else:
                name = user_profile_dict.get('name') or self.db_manager.get_user_nickname(message.user_id) or message.user_id
            
            # Create message dict
            msg_dict = {
                "role": message.role,
                "content": message.content,
                "user_id": message.user_id,
                "ts": message.ts,
                "name": name
            }
            
            # Add to message queue
            conv_data["message_queue"].append(msg_dict)
            conv_data["participants"].add(name)
            
            # If queue is full, flush older messages
            if len(conv_data["message_queue"]) >= self.message_queue_size:
                messages_to_flush = list(conv_data["message_queue"])[:self.flush_threshold]
                
                # Generate memory from flushed messages
                self._generate_and_store_memory(messages_to_flush, channel)
                
                # Convert to Message objects and save to DB
                db_messages = []
                for msg in messages_to_flush:
                    db_messages.append(Message(
                        user_id=msg["user_id"],
                        channel_name=channel,
                        content=msg["content"],
                        ts=msg["ts"],
                        role=msg.get("role", "user")
                    ))
                
                # Batch save to DB
                if db_messages:
                    self._batch_save_messages(db_messages)
                    logger.info(f"Flushed {len(db_messages)} messages for channel {channel}")
                    
                # Remove flushed messages from queue
                for _ in range(self.flush_threshold):
                    conv_data["message_queue"].popleft()
                    
                self.last_db_writes[channel] = time.time()
            
            # If enough time passed, flush messages without waiting for queue to fill
            elif time.time() - self.last_db_writes[channel] > self.db_write_interval:
                messages_to_flush = list(conv_data["message_queue"])[:self.flush_threshold]
                if messages_to_flush:
                    # Convert to Message objects and save to DB
                    db_messages = []
                    for msg in messages_to_flush:
                        db_messages.append(Message(
                            user_id=msg["user_id"],
                            channel_name=channel,
                            content=msg["content"],
                            ts=msg["ts"],
                            role=msg.get("role", "user")
                        ))
                    
                    # Batch save to DB
                    self._batch_save_messages(db_messages)
                    logger.info(f"Time-based flush of {len(db_messages)} messages for channel {channel}")
                    
                    # Remove flushed messages from queue
                    for _ in range(min(self.flush_threshold, len(conv_data["message_queue"]))):
                        conv_data["message_queue"].popleft()
                        
                    self.last_db_writes[channel] = time.time()

    def get_context(self, channel: str) -> Dict:
        """Get the current context for a channel
        
        Returns:
            Dict with:
                - messages: List of messages from message queue
                - latest_memory: Latest long-term memory if available, None otherwise
        """
        conv_data = self._get_or_create_channel_queues(channel)
        
        with self.queue_locks[channel]:
            # Get latest memory if available
            latest_memory = None
            if conv_data["memory_queue"]:
                latest_memory = conv_data["memory_queue"][-1]
            
            return {
                "messages": list(conv_data["message_queue"]),
                "latest_memory": latest_memory
            }

    def _generate_and_store_memory(self, messages: List[Dict], channel: str) -> None:
        """Generate and store long-term memory from messages"""
        try:
            if not messages:
                return
                
            # Get conversation data for memory queue access
            conv_data = self.conversations.get(channel, {
                "memory_queue": deque(maxlen=self.memory_queue_size)
            })
                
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
        """Background task for periodic DB writes"""
        for channel in list(self.conversations.keys()):
            if channel in self.queue_locks:
                with self.queue_locks[channel]:
                    try:
                        conv_data = self.conversations[channel]
                        if len(conv_data["message_queue"]) > 0:
                            messages_to_flush = list(conv_data["message_queue"])[:self.flush_threshold]
                            if messages_to_flush:
                                # Convert to Message objects
                                db_messages = []
                                for msg in messages_to_flush:
                                    db_messages.append(Message(
                                        user_id=msg["user_id"],
                                        channel_name=channel,
                                        content=msg["content"],
                                        ts=msg["ts"],
                                        role=msg.get("role", "user")
                                    ))
                                
                                # Batch save to DB
                                self._batch_save_messages(db_messages)
                                logger.info(f"Periodic flush of {len(db_messages)} messages for channel {channel}")
                                
                                # Remove flushed messages from queue
                                for _ in range(min(self.flush_threshold, len(conv_data["message_queue"]))):
                                    conv_data["message_queue"].popleft()
                                    
                                self.last_db_writes[channel] = time.time()
                    except Exception as e:
                        logger.error(f"Error in periodic write for channel {channel}: {str(e)}")

    def stop(self):
        """Stop the background task gracefully"""
        self._stop_event.set()
        # Flush all queues before stopping
        for channel in list(self.conversations.keys()):
            self.save_all_queues(channel)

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
                SELECT user_id, channel_name, content, ts, role, nickname 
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
                    'role': row[4],
                    'name': row[5] or row[0]  # Use nickname if available, fallback to user_id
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

    def save_all_queues(self, channel: str) -> None:
        """Save all queues for a channel to the database
        
        Args:
            channel (str): Channel name to save queues for
        """
        try:
            if channel not in self.conversations:
                return
                
            with self.queue_locks[channel]:
                # Get all messages from the queue
                conv_data = self.conversations[channel]
                all_messages = []
                
                # Convert all messages to Message objects
                for msg in list(conv_data["message_queue"]):
                    all_messages.append(Message(
                        user_id=msg["user_id"],
                        channel_name=channel,
                        content=msg["content"],
                        ts=msg["ts"],
                        role=msg.get("role", "user")
                    ))
                
                # Batch save all messages
                if all_messages:
                    self._batch_save_messages(all_messages)
                    logger.info(f"Saved {len(all_messages)} messages for channel {channel}")
                    
                # Clear queue after successful save
                conv_data["message_queue"].clear()
                self.last_db_writes[channel] = time.time()
                
        except Exception as e:
            logger.error(f"Error saving queues for channel {channel}: {str(e)}") 