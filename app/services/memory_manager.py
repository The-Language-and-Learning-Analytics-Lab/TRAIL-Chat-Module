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
        self.message_queue_size = 50  # Maximum queue size
        self.active_queue_size = 20   # Size for keeping recent messages in memory
        self.flush_threshold = 30     # Total desired queue size (should be > active_queue_size)
        self.critical_threshold = 40  # When queue reaches this size, force a flush
        self.memory_queue_size = 2    # Keep last 2 long-term memories in memory
        self.memory_generation_threshold = self.flush_threshold  # Generate memory when flushing
        self.llm_cache = LLMCache(cache_dir="cache/memory")
        
        # Initialize queues and locks
        self.conversations = {}  # Keep for compatibility, but use as queue storage
        self.queue_locks = {}  # Lock per channel
        self.lock = BoundedSemaphore(1)  # Global lock for creating new channel locks
        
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
        """Get or create queues for a channel
        
        Args:
            channel (str): The channel name to get or create queues for
            
        Returns:
            Dict: The conversation data for the channel
        """
        def create_empty_channel_data():
            """Create a new channel data structure with all required fields"""
            return {
                "message_queue": deque(maxlen=self.message_queue_size),
                "memories": deque(maxlen=self.memory_queue_size),
                "memory_queue": deque(maxlen=self.memory_queue_size),
                "last_processed_ts": 0,
                "participants": set(),
                "buffer_queue": deque(maxlen=self.flush_threshold)
            }
            
        try:
            # Check if channel exists
            if channel not in self.conversations:
                with self.lock:
                    # Double check after acquiring lock
                    if channel not in self.conversations:
                        logger.info(f"Creating new channel queues for {channel}")
                        # Initialize new channel data
                        self.conversations[channel] = create_empty_channel_data()
                        
                        # Create lock for this channel
                        self.queue_locks[channel] = BoundedSemaphore(1)
                        
                        # Try to load initial messages from database
                        try:
                            initial_messages = self.db_manager.get_history({'room_id': channel})
                            logger.info(f"Loaded {len(initial_messages)} initial messages for {channel}")
                            
                            # Add messages to queue
                            for msg in initial_messages:
                                message_dict = {
                                    "user_id": msg['user_id'],
                                    "channel_name": channel,
                                    "content": msg['content'],
                                    "ts": msg['timestamp'],
                                    "role": msg.get('role', 'user'),
                                    "name": msg.get('nickname', msg['user_id'])
                                }
                                self.conversations[channel]["message_queue"].append(message_dict)
                                self.conversations[channel]["participants"].add(message_dict["name"])
                                
                            # Load recent memories
                            try:
                                recent_memories = self._get_recent_memories(channel)
                                if recent_memories:
                                    self.conversations[channel]["memory_queue"].extend(recent_memories)
                            except Exception as mem_error:
                                logger.error(f"Error loading memories for {channel}: {str(mem_error)}")
                                
                        except Exception as e:
                            logger.error(f"Error loading initial messages for {channel}: {str(e)}")
                            # Continue with empty queue
                            pass
                            
                        logger.info(f"Initialized channel {channel} with {len(self.conversations[channel]['message_queue'])} messages and {len(self.conversations[channel]['memories'])} memories")
                    
            # Verify all required fields exist
            conv_data = self.conversations[channel]
            empty_data = create_empty_channel_data()
            
            # Add any missing fields
            for key in empty_data:
                if key not in conv_data:
                    logger.warning(f"Adding missing field '{key}' to channel {channel}")
                    conv_data[key] = empty_data[key]
                    
            # Ensure proper types for data structures
            if not isinstance(conv_data["message_queue"], deque):
                conv_data["message_queue"] = deque(conv_data["message_queue"], maxlen=self.message_queue_size)
            if not isinstance(conv_data["memories"], deque):
                conv_data["memories"] = deque(conv_data["memories"], maxlen=self.memory_queue_size)
            if not isinstance(conv_data["memory_queue"], deque):
                conv_data["memory_queue"] = deque(conv_data["memory_queue"], maxlen=self.memory_queue_size)
            if not isinstance(conv_data["participants"], set):
                conv_data["participants"] = set(conv_data["participants"] if isinstance(conv_data["participants"], (list, set)) else [])
            if not isinstance(conv_data["buffer_queue"], deque):
                conv_data["buffer_queue"] = deque(conv_data.get("buffer_queue", []), maxlen=self.flush_threshold)
                
            return conv_data
            
        except Exception as e:
            logger.error(f"Error in get_or_create_channel_queues for {channel}: {str(e)}", exc_info=True)
            # Return empty conversation data as fallback
            return create_empty_channel_data()
        
    def add_message(self, message: Message, user_profile_dict: Dict[str, str]) -> None:
        """Add a new message to memory"""
        channel = message.channel_name
        
        # First acquire a lock to ensure thread-safe channel initialization
        if channel not in self.queue_locks:
            with self.lock:  # Global lock for creating new channel locks
                if channel not in self.queue_locks:
                    self.queue_locks[channel] = BoundedSemaphore(1)
        
        # Now get or create the channel queues
        try:
            with self.queue_locks[channel]:
                conv_data = self._get_or_create_channel_queues(channel)
                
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
                
                # Check for duplicates before adding
                msg_key = (msg_dict["user_id"], msg_dict["content"], msg_dict["ts"])
                existing_keys = {(m["user_id"], m["content"], m["ts"]) for m in conv_data["message_queue"]}
                
                if msg_key not in existing_keys:
                    # Add to message queue only if not a duplicate
                    conv_data["message_queue"].append(msg_dict)
                    conv_data["participants"].add(name)
                    
                    queue_size = len(conv_data["message_queue"])
                    
                    # Determine if we should flush based on different conditions
                    should_flush = (
                        queue_size >= self.flush_threshold or  # Normal flush threshold
                        queue_size >= self.critical_threshold or  # Critical size reached
                        time.time() - self.last_db_writes.get(channel, 0) > self.db_write_interval  # Time threshold
                    )
                    
                    if should_flush:
                        # If we're at critical threshold, try to flush everything
                        force_all = queue_size >= self.critical_threshold
                        self._flush_messages(channel, conv_data, force_all=force_all)
                else:
                    logger.debug(f"Skipped duplicate message from {message.user_id} at {message.ts}")
            
        except Exception as e:
            logger.error(f"Error adding message to memory for channel {channel}: {str(e)}", exc_info=True)
            # Ensure lock is released in case of error
            if channel in self.queue_locks and self.queue_locks[channel].locked():
                self.queue_locks[channel].release()

    def _flush_messages(self, channel: str, conv_data: Dict, force_all: bool = False) -> None:
        """Flush messages from queue to database
        
        Args:
            channel: The channel to flush messages for
            conv_data: The conversation data containing the queue
            force_all: If True, attempt to flush all messages except active_queue_size
        """
        try:
            # Determine how many messages to flush
            queue_size = len(conv_data["message_queue"])
            
            # If queue size is less than flush threshold, no need to flush
            if not force_all and queue_size <= self.flush_threshold:
                return
                
            # Always keep active_queue_size most recent messages
            num_to_keep = self.active_queue_size
            num_to_flush = queue_size - num_to_keep
            
            if num_to_flush <= 0:
                return
                
            # Get the messages to flush (older messages first)
            messages_to_flush = []
            for _ in range(num_to_flush):
                if len(conv_data["message_queue"]) > num_to_keep:
                    messages_to_flush.append(conv_data["message_queue"].popleft())
                
            if not messages_to_flush:
                return
                
            # Generate memory from flushed messages
            self._generate_and_store_memory(messages_to_flush, channel)
                
            # Convert to Message objects and save to DB
            db_messages = []
            seen_messages = set()  # Track unique messages
            
            for msg in messages_to_flush:
                # Create a unique key for the message
                msg_key = (msg["user_id"], msg["content"], msg["ts"])
                if msg_key not in seen_messages:
                    seen_messages.add(msg_key)
                    db_messages.append(Message(
                        user_id=msg["user_id"],
                        channel_name=channel,
                        content=msg["content"],
                        ts=msg["ts"],
                        role=msg.get("role", "user")
                    ))
            
            # Batch save to DB
            if db_messages:
                try:
                    self._batch_save_messages(db_messages)
                    logger.info(f"Flushed {len(db_messages)} messages for channel {channel}, keeping {len(conv_data['message_queue'])} recent messages")
                    self.last_db_writes[channel] = time.time()
                except Exception as db_error:
                    logger.error(f"Database write failed for channel {channel}: {str(db_error)}")
                    # Messages are already removed from queue, can't recover them
                    
                    # If queue is getting too full, log a warning
                    if queue_size >= self.critical_threshold:
                        logger.warning(f"Message queue for channel {channel} is at {queue_size}/{self.message_queue_size} capacity")
                
        except Exception as e:
            logger.error(f"Error flushing messages for channel {channel}: {str(e)}", exc_info=True)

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
                # Try to extract JSON from response (may be wrapped in markdown code blocks)
                json_text = response.strip()
                
                # Remove markdown code blocks if present
                if json_text.startswith("```"):
                    # Find the first newline after ```
                    first_newline = json_text.find("\n")
                    if first_newline != -1:
                        # Check if it's a json code block
                        if "json" in json_text[:first_newline].lower():
                            json_text = json_text[first_newline+1:]
                        else:
                            json_text = json_text[first_newline+1:]
                    
                    # Remove closing ```
                    if json_text.endswith("```"):
                        json_text = json_text[:-3]
                    elif "```" in json_text:
                        # Find last occurrence of ```
                        last_block = json_text.rfind("```")
                        json_text = json_text[:last_block]
                
                json_text = json_text.strip()
                
                # Parse JSON response
                memory_dict = json.loads(json_text)
                return memory_dict
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse memory response as JSON: {str(e)}")
                logger.debug(f"Response that failed to parse: {response[:500]}")  # Log first 500 chars for debugging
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
                    # Check if message already exists
                    cursor.execute('''
                        SELECT COUNT(*) FROM history 
                        WHERE user_id = ? AND channel_name = ? AND content = ? AND ts = ?
                    ''', (
                        message.user_id,
                        message.channel_name,
                        message.content,
                        message.ts
                    ))
                    
                    if cursor.fetchone()[0] == 0:  # Message doesn't exist
                        # Get nickname for the user
                        nickname = self.db_manager.get_user_nickname(message.user_id) or message.user_id
                        
                        cursor.execute('''
                            INSERT INTO history (
                                user_id, channel_name, content, ts, type, role, nickname
                            ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        ''', (
                            message.user_id,
                            message.channel_name,
                            message.content,
                            message.ts,
                            getattr(message, 'type', 'chat'),
                            message.role,
                            nickname
                        ))
                        logger.debug(f"Inserted new message from {message.user_id} at {message.ts}")
                    else:
                        logger.debug(f"Skipped duplicate message from {message.user_id} at {message.ts}")
                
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
        channels_to_process = list(self.conversations.keys())
        for channel in channels_to_process:
            if channel not in self.queue_locks:
                continue
                
            lock = self.queue_locks[channel]
            if not lock.acquire(blocking=False):  # Non-blocking to prevent deadlocks
                logger.warning(f"Skipping periodic write for channel {channel} - lock busy")
                continue
                
            try:
                conv_data = self.conversations[channel]
                if len(conv_data["message_queue"]) > 0:
                    self._flush_messages(channel, conv_data)
            except Exception as e:
                logger.error(f"Error in periodic write for channel {channel}: {str(e)}", exc_info=True)
            finally:
                lock.release()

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

    def save_all_queues(self, channel: str, cleanup: bool = False) -> None:
        """Save all queued messages for a channel to database
        
        Args:
            channel: The channel to save queues for
            cleanup: If True, remove the channel data after saving. Default False.
        """
        # First check if we have any data to save
        if channel not in self.conversations:
            logger.warning(f"Channel {channel} not found in conversations during save_all_queues (cleanup={cleanup})")
            logger.debug(f"Available channels: {list(self.conversations.keys())}")
            return
            
        # Ensure we have a lock for this channel
        if channel not in self.queue_locks:
            with self.lock:  # Global lock for creating new channel locks
                if channel not in self.queue_locks:
                    self.queue_locks[channel] = BoundedSemaphore(1)
                    logger.debug(f"Created new lock for channel {channel}")
        
        try:
            with self.queue_locks[channel]:
                # Double-check the channel still exists after acquiring lock
                if channel not in self.conversations:
                    logger.warning(f"Channel {channel} disappeared while waiting for lock in save_all_queues")
                    return
                    
                conv_data = self.conversations[channel]
                queue_size = len(conv_data["message_queue"])
                logger.info(f"Saving queues for channel {channel}: {queue_size} messages (cleanup={cleanup})")
                
                if queue_size > 0:
                    try:
                        # Convert to Message objects and save to DB
                        db_messages = []
                        seen_messages = set()  # Track unique messages
                        
                        # Create a copy of the queue to avoid modifying while iterating
                        messages_to_process = list(conv_data["message_queue"])
                        
                        for msg in messages_to_process:
                            # Create a unique key for the message
                            msg_key = (msg["user_id"], msg["content"], msg["ts"])
                            if msg_key not in seen_messages:
                                seen_messages.add(msg_key)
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
                            logger.info(f"Saved {len(db_messages)} messages for channel {channel}")
                            
                            # Only clear queue after successful save AND if cleanup is requested
                            if cleanup:
                                conv_data["message_queue"].clear()
                                logger.info(f"Cleared message queue for channel {channel}")
                        
                    except Exception as e:
                        logger.error(f"Error saving messages for channel {channel}: {str(e)}")
                        # Don't clear queue if save failed
                        return
                    
                # Clean up channel data if requested and save was successful
                if cleanup:
                    try:
                        # Remove channel data
                        self.conversations.pop(channel, None)
                        self.last_db_writes.pop(channel, None)
                        logger.info(f"Cleaned up channel {channel} data")
                        
                        # Remove lock last
                        with self.lock:
                            self.queue_locks.pop(channel, None)
                            logger.info(f"Removed lock for channel {channel}")
                    except Exception as e:
                        logger.error(f"Error cleaning up channel {channel}: {str(e)}")
            
        except Exception as e:
            logger.error(f"Error in save_all_queues for channel {channel}: {str(e)}", exc_info=True)
            # Ensure cleanup still happens if requested
            if cleanup:
                try:
                    with self.lock:
                        self.conversations.pop(channel, None)
                        self.last_db_writes.pop(channel, None)
                        self.queue_locks.pop(channel, None)
                        logger.info(f"Forced cleanup of channel {channel} after error")
                except Exception as cleanup_error:
                    logger.error(f"Error during forced cleanup of channel {channel}: {str(cleanup_error)}") 