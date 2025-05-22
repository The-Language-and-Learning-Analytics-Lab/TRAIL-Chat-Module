from typing import Dict, Optional, List, Tuple
import eventlet
import time
import logging
from eventlet.queue import Queue, Empty
from .action_manager import ActionManager
from ..models.models import Message, BotConfig
import numpy as np
from ..utils.openai_utils import get_embedding

logger = logging.getLogger(__name__)

class BackgroundTaskManager:
    def __init__(self, config: BotConfig, socketio):
        self.config = config
        self.socketio = socketio
        self.action_manager = ActionManager(config)
        self.queues: Dict[str, List[Tuple[Message, Dict]]] = {}  # room_name -> list of (message, user_profile)
        self.timers: Dict[str, eventlet.Timeout] = {}  # room_name -> timer
        self.debounce = 1.5  # seconds to wait for "pause"
        self.responded_intents = {}  # room_name -> List[Tuple[np.ndarray, float]]
        self.lock = eventlet.semaphore.Semaphore()
        self.room_tasks = {}  # room_name -> task info
        self.message_queues = {}  # room_name -> Queue()
        self.processing_locks = {}  # room_name -> eventlet.semaphore.Semaphore()
        self.last_response_times = {}  # room_name -> timestamp
        self.conversation_pace = {}  # room_name -> {'pace': 'normal', 'last_update': timestamp}
        
    def start_room_task(self, room_name: str, pipeline) -> None:
        """Start a background task for a room"""
        if room_name not in self.room_tasks:
            self.room_tasks[room_name] = {
                'pipeline': pipeline,
                'active': True,
                'greenlet': None
            }
            self.message_queues[room_name] = Queue()
            self.processing_locks[room_name] = eventlet.semaphore.Semaphore()
            self.last_response_times[room_name] = 0
            self.conversation_pace[room_name] = {'pace': 'normal', 'last_update': time.time()}
            self.responded_intents[room_name] = []  # Initialize empty list for this room
            
            # Start processing greenlet
            greenlet = eventlet.spawn(self._start_processing_thread, room_name)
            self.room_tasks[room_name]['greenlet'] = greenlet
            logger.info(f"Started background task for room {room_name}")

    def stop_room_task(self, room_name: str) -> None:
        """Stop the background task for a room"""
        if room_name in self.room_tasks:
            self.room_tasks[room_name]['active'] = False
            if self.room_tasks[room_name]['greenlet']:
                self.room_tasks[room_name]['greenlet'].kill()
            del self.room_tasks[room_name]
            del self.message_queues[room_name]
            del self.processing_locks[room_name]
            del self.last_response_times[room_name]
            del self.conversation_pace[room_name]
            logger.info(f"Stopped background task for room {room_name}")

    def add_message(self, room_name: str, message: Message, user_profile: Dict) -> None:
        """Add a message to the room's queue"""
        if room_name in self.message_queues:
            self.message_queues[room_name].put((message, user_profile))
            logger.debug(f"Added message to queue for room {room_name}, started new timer")

    def _start_processing_thread(self, room_name: str) -> None:
        """Start the message processing thread for a room"""
        while self.room_tasks[room_name]['active']:
            try:
                # Get message batch
                messages = []
                start_time = time.time()
                
                # Wait for first message
                logger.info(f"Waiting for first message in room {room_name}")
                first_msg = self.message_queues[room_name].get(timeout=3.0)  # Increased from 2.0 to 3.0 seconds
                messages.append(first_msg)
                logger.info(f"Received first message at {time.time() - start_time:.2f}s")
                
                # Try to get more messages for 4.0 seconds
                collection_end_time = time.time() + 4.0  # Increased from 3.0 to 4.0 seconds
                while time.time() < collection_end_time:
                    try:
                        # Use a shorter timeout for each message to be more responsive
                        msg = self.message_queues[room_name].get(timeout=0.2)
                        messages.append(msg)
                        logger.info(f"Added message to batch at {time.time() - start_time:.2f}s. Batch size: {len(messages)}")
                        
                        # If we got a message quickly, extend the collection window
                        if time.time() - start_time < 3.0:  # Increased from 2.0 to 3.0 seconds
                            collection_end_time = time.time() + 4.0  # Reset the window to 4.0 seconds
                            logger.info(f"Extended collection window due to quick message. New end time: {collection_end_time - time.time():.2f}s remaining")
                    except Empty:
                        # If no message received, check if we should continue waiting
                        if time.time() < collection_end_time:
                            eventlet.sleep(0.1)  # Short sleep before trying again
                            continue
                        break
                
                if messages:
                    logger.info(f"Processing batch of {len(messages)} messages collected over {time.time() - start_time:.2f}s")
                    self._process_message_batch(room_name, messages)
                    
            except Empty:
                eventlet.sleep(0.1)  # Use eventlet sleep instead of time.sleep
                continue
            except Exception as e:
                logger.error(f"Error in processing thread for room {room_name}: {str(e)}")
                eventlet.sleep(1.0)  # Use eventlet sleep instead of time.sleep

    def _process_message_batch(self, room_name: str, messages: List[Tuple[Message, Dict]]) -> None:
        """Process a batch of messages"""
        try:
            with self.processing_locks[room_name]:
                # Log the batch of messages being processed
                logger.info(f"Processing message batch for room {room_name}:")
                for i, (msg, profile) in enumerate(messages):
                    logger.info(f"Message {i+1}: [User: {msg.user_id}] [Time: {msg.ts}] [Content: {msg.content[:100]}...]")
                
                # Get the latest message for response timing
                latest_message, latest_profile = messages[-1]
                
                # Update conversation pace
                self._update_conversation_pace(room_name, messages)
                
                # Get minimum time between responses based on pace
                min_time = self._get_min_time_between_responses(room_name)
                
                # Check if enough time has passed since last response
                current_time = time.time()
                if current_time - self.last_response_times[room_name] < min_time:
                    logger.info(f"Skipping response due to minimum time requirement. Time since last response: {current_time - self.last_response_times[room_name]:.2f}s")
                    return
                
                # Add all messages in batch to memory manager
                pipeline = self.room_tasks[room_name]['pipeline']
                if hasattr(pipeline, 'memory_manager'):
                    for message, _ in messages:
                        pipeline.memory_manager.add_message(room_name, message)
                
                # Get context including all messages in batch
                context = pipeline.memory_manager.get_recent_context(room_name)
                logger.info(f"Retrieved context with {len(context)} messages from memory manager")
                
                # Check if we should respond to the latest message
                if self._should_respond(room_name, latest_message):
                    logger.info(f"Decided to respond to message: [User: {latest_message.user_id}] [Content: {latest_message.content[:100]}...]")
                    
                    # Process message through pipeline with full batch context
                    response = pipeline.process_message(latest_message, latest_profile)
                    
                    if response:
                        # Calculate typing delay based on response length
                        if hasattr(pipeline, 'response_generator'):
                            typing_delay = pipeline.response_generator._calculate_typing_delay(response)
                            logger.info(f"Calculated typing delay: {typing_delay:.2f}s for response length: {len(response)} chars")
                        else:
                            # Fallback to a simple delay if response_generator is not available
                            typing_delay = len(response) / 10  # Rough estimate: 10 chars per second
                            logger.info(f"Using fallback typing delay: {typing_delay:.2f}s for response length: {len(response)} chars")
                        
                        # Update last response time
                        self.last_response_times[room_name] = current_time
                        
                        # Cache the response intent
                        self._cache_response_intent(room_name, latest_message.content)
                        
                        # Create AI message object for storage
                        ai_message = Message(
                            content=response,
                            user_id='assistant',
                            channel_name=room_name,
                            ts=current_time + typing_delay,
                            type='chat',
                            role='assistant'
                        )
                        
                        # Save AI response to memory manager
                        if hasattr(pipeline, 'memory_manager'):
                            pipeline.memory_manager.add_message(room_name, ai_message)
                        
                        # Emit typing indicator
                        self.socketio.emit('typing', {
                            'user': 'AI',
                            'user_id': 'assistant',
                            'timestamp': current_time
                        }, room=room_name, namespace='/')
                        
                        # Wait for typing delay
                        # eventlet.sleep(typing_delay)
                        
                        # Emit response
                        self.socketio.emit('message', {
                            'user': 'AI',
                            'user_id': 'assistant',
                            'text': response,
                            'timestamp': current_time + typing_delay,
                            'message_id': f"assistant:{response}:{current_time + typing_delay}"
                        }, room=room_name, namespace='/')
                        logger.info(f"Emitted response: [Length: {len(response)} chars] [Delay: {typing_delay:.2f}s]")
                else:
                    logger.info(f"Decided not to respond to message: [User: {latest_message.user_id}] [Content: {latest_message.content[:100]}...]")
                        
        except Exception as e:
            logger.error(f"Error processing message batch for room {room_name}: {str(e)}")

    def _update_conversation_pace(self, room_name: str, messages: List[Tuple[Message, Dict]]) -> None:
        """Update the conversation pace based on message timing"""
        if len(messages) < 2:
            return
            
        # Calculate average time between messages
        intervals = []
        for i in range(1, len(messages)):
            prev_time = messages[i-1][0].ts
            curr_time = messages[i][0].ts
            intervals.append(curr_time - prev_time)
            
        avg_interval = sum(intervals) / len(intervals)
        
        # Update pace
        if avg_interval < 2.0:
            self.conversation_pace[room_name]['pace'] = 'rapid'
        elif avg_interval < 5.0:
            self.conversation_pace[room_name]['pace'] = 'moderate'
        else:
            self.conversation_pace[room_name]['pace'] = 'normal'
            
        self.conversation_pace[room_name]['last_update'] = time.time()

    def _get_min_time_between_responses(self, room_name: str) -> float:
        """Get minimum time between responses based on conversation pace"""
        pace = self.conversation_pace[room_name]['pace']
        if pace == 'rapid':
            return 1.0
        elif pace == 'moderate':
            return 2.5
        return 5.0

    def _should_respond(self, room_name: str, message: Message) -> bool:
        """Check if we should respond to this message"""
        # Check if message is similar to recent responses
        if self._is_similar_to_recent_responses(room_name, message.content):
            return False
            
        # Get pipeline and check if it should respond
        pipeline = self.room_tasks[room_name]['pipeline']
        if hasattr(pipeline, 'action_manager'):
            # Get recent context for the action manager
            context = pipeline.memory_manager.get_recent_context(room_name)
            # Add the current message to the context
            message_dict = {
                'role': message.role,
                'content': message.content,
                'user_id': message.user_id,
                'ts': message.ts,
                'type': message.type,
                'name': message.user_id  # Add name field for consistency
            }
            context.append(message_dict)
            return pipeline.action_manager.should_respond(context, message)  # Pass Message object directly
        return True

    def _is_similar_to_recent_responses(self, room_name: str, content: str) -> bool:
        """Check if content is similar to recent responses using OpenAI embeddings"""
        try:
            # Get message embedding
            content_embedding = get_embedding(content)
            
            # Clean old responses (older than 5 minutes)
            current_time = time.time()
            self.responded_intents[room_name] = [
                (emb, ts) for emb, ts in self.responded_intents[room_name]
                if current_time - ts < 300
            ]
            
            # Check similarity with recent responses
            for emb, _ in self.responded_intents[room_name]:
                similarity = np.dot(content_embedding, emb) / (
                    np.linalg.norm(content_embedding) * np.linalg.norm(emb)
                )
                if similarity > 0.8:  # High similarity threshold
                    return True
            return False
        except Exception as e:
            logger.error(f"Error checking response similarity: {str(e)}")
            return False

    def _cache_response_intent(self, room_name: str, content: str) -> None:
        """Cache the intent of a response using OpenAI embeddings"""
        try:
            embedding = get_embedding(content)
            self.responded_intents[room_name].append((embedding, time.time()))
            # Keep only last 10 responses
            self.responded_intents[room_name] = self.responded_intents[room_name][-10:]
        except Exception as e:
            logger.error(f"Error caching response intent: {str(e)}") 