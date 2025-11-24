import gevent.monkey
# Patch everything EXCEPT threading to avoid conflicts with fork handling
gevent.monkey.patch_all(thread=False, socket=True)

import logging
import time
from typing import Dict, Optional, Union, Tuple
from ..models.models import Message
from ..models.web_config import WebBotConfig
from ..pipelines.pipeline_base import BasePipeline
from ..services.action_manager import ActionManager
from ..services.personality import Personality, default_personality
from ..services.response_generator import ResponseGenerator
from ..services.database_manager import DatabaseManager
from ..services.memory_manager import MemoryManager
from ..sample_info.tasks import desert_survival_task
import socket
import gevent
from gevent.event import Event, AsyncResult
from gevent.queue import Queue, Empty
from gevent.greenlet import Greenlet
from gevent.lock import BoundedSemaphore
import os
import atexit
import threading
import signal

logger = logging.getLogger(__name__)

def cleanup_gevent_threads():
    """Clean up gevent threads on process exit"""
    try:
        hub = gevent.get_hub()
        if hub is not None:
            hub.destroy(destroy_loop=True)
            hub.threadpool = None
            logger.info("Cleaned up gevent hub and threads")
    except Exception as e:
        logger.error(f"Error cleaning up gevent threads: {str(e)}")

# Register cleanup function
atexit.register(cleanup_gevent_threads)

def handle_fork():
    """Handle forking by reinitializing gevent"""
    try:
        if hasattr(os, 'fork'):
            # Stop any running greenlets
            for greenlet in list(gevent.greenlet.Greenlet.getall()):
                try:
                    if not greenlet.dead:
                        greenlet.kill(block=False)
                except Exception:
                    pass
                    
            # Reinitialize gevent
            gevent.reinit()
            gevent.get_hub()
            logger.info("Successfully reinitialized gevent after fork")
    except Exception as e:
        logger.error(f"Error handling fork: {str(e)}")

# Handle SIGCHLD to prevent zombie processes
def handle_sigchld(signum, frame):
    try:
        while True:
            pid, status = os.waitpid(-1, os.WNOHANG)
            if pid == 0:
                break
    except ChildProcessError:
        pass

signal.signal(signal.SIGCHLD, handle_sigchld)

class MessageProcessor:
    """Dedicated message processor class"""
    
    def __init__(self, pipeline):
        self.pipeline = pipeline
        self.processing_lock = BoundedSemaphore(1)
        self.message_queue = Queue(maxsize=1)
        self.response_queue = Queue(maxsize=1)
        self.stop_event = Event()
        self.processor_greenlet = None
        self.last_process_time = 0
        self.consecutive_errors = 0
        
    def start(self):
        """Start the message processor"""
        if self.processor_greenlet is not None:
            self.stop()
        self.stop_event.clear()
        self.processor_greenlet = gevent.spawn(self._process_loop)
        logger.info("Message processor started")
        
    def stop(self):
        """Stop the message processor"""
        self.stop_event.set()
        if self.processor_greenlet is not None:
            try:
                self.processor_greenlet.kill(block=False, timeout=2)
            except Exception as e:
                logger.error(f"Error killing processor greenlet: {str(e)}")
            finally:
                self.processor_greenlet = None
        self._clear_queues()
        logger.info("Message processor stopped")
        
    def _clear_queues(self):
        """Clear message and response queues"""
        while not self.message_queue.empty():
            try:
                self.message_queue.get_nowait()
            except Empty:
                pass
        while not self.response_queue.empty():
            try:
                self.response_queue.get_nowait()
            except Empty:
                pass
                
    def submit_message(self, message: Message, user_profile: Dict[str, str]) -> AsyncResult:
        """Submit a message for processing and return an AsyncResult"""
        result = AsyncResult()
        if self.stop_event.is_set():
            result.set(None)
            return result
            
        try:
            self.message_queue.put((message, user_profile, result), timeout=self.pipeline.QUEUE_TIMEOUT)
            logger.info(f"Submitted message for processing: {message.content[:50]}...")
        except gevent.queue.Full:
            logger.warning("Message queue full, message rejected")
            result.set(None)
        return result
        
    def _check_experiment_time(self) -> bool:
        """Check if experiment time has ended"""
        if not self.pipeline._end_time:
            return False
            
        current_time = time.time()
        if current_time >= self.pipeline._end_time:
            # Double check with database
            try:
                if self.pipeline.room_name:
                    room_info = self.pipeline.db_manager.get_room_info(self.pipeline.room_name)
                    if room_info and 'end_time' in room_info:
                        self.pipeline._end_time = float(room_info['end_time'])
                        # Recheck with updated end time
                        return current_time >= self.pipeline._end_time
            except Exception as e:
                logger.error(f"Error checking experiment end time: {str(e)}")
                return False
                
        return current_time >= self.pipeline._end_time
        
    def _process_loop(self):
        """Main processing loop"""
        while not self.stop_event.is_set():
            try:
                # Check experiment end time
                if self._check_experiment_time():
                    logger.info(f"Experiment time ended (end_time: {self.pipeline._end_time}, current: {time.time()})")
                    self.stop()
                    break
                    
                # Get next message
                try:
                    message, user_profile, result = self.message_queue.get(timeout=self.pipeline.QUEUE_TIMEOUT)
                except Empty:
                    gevent.sleep(self.pipeline.RESPONSE_CHECK_INTERVAL)
                    continue
                    
                # Process message with lock
                with self.processing_lock:
                    try:
                        # Ensure minimum time between responses
                        time_since_last = time.time() - self.last_process_time
                        if time_since_last < self.pipeline.MIN_TIME_BETWEEN_RESPONSES:
                            gevent.sleep(self.pipeline.MIN_TIME_BETWEEN_RESPONSES - time_since_last)
                        
                        # Process message
                        response = self.pipeline._process_message_internal(message, user_profile)
                        self.last_process_time = time.time()
                        self.consecutive_errors = 0
                        
                        # Set result
                        result.set(response)
                        logger.info(f"Processed message successfully: {message.content[:50]}...")
                        
                    except Exception as e:
                        logger.error(f"Error processing message: {str(e)}", exc_info=True)
                        self.consecutive_errors += 1
                        result.set_exception(e)
                        
                        if self.consecutive_errors >= 3:
                            logger.error("Too many consecutive errors, resetting processor")
                            self.stop()
                            self.start()
                            break
                            
            except Exception as e:
                logger.error(f"Error in process loop: {str(e)}", exc_info=True)
                gevent.sleep(1)  # Prevent tight error loop

class WebPipeline(BasePipeline):
    # Class-level constants for timing and interruption control
    MAX_PROCESS_TIMEOUT = 60.0  # Maximum seconds to wait for a response
    INTERRUPT_WAIT_TIMEOUT = 1  # Seconds to wait for interruption
    MAX_CONSECUTIVE_INTERRUPTS = 3  # Maximum number of consecutive interruptions
    MIN_TIME_BETWEEN_RESPONSES = 0.5  # Minimum seconds between responses
    QUEUE_TIMEOUT = 5.0  # Seconds to wait for queue operations
    RESPONSE_CHECK_INTERVAL = 0.1  # Seconds between response checks
    
    def __init__(self, config: WebBotConfig, room_name: str = None, task: str = None, personality: Optional[Personality] = None):
        """Initialize the web pipeline with config and optional room name and task"""
        # Handle forking first
        handle_fork()
        
        self.config = config
        self.room_name = room_name
        self._message_queue = Queue(maxsize=1)  # Queue for handling messages
        self._response_queue = Queue(maxsize=1)  # Queue for responses
        self._current_greenlet = None
        self._last_response_time = 0
        self._consecutive_interrupts = 0
        self._running = True  # Flag to control the processing loop
        self._end_time = None  # Store experiment end time
        self._stop_event = Event()  # Event for stopping the processing loop
        
        # Initialize managers
        self.db_manager = DatabaseManager(config)
        self.memory_manager = MemoryManager(config)
        
        # Initialize task first
        if room_name:
            saved_task = self.db_manager.load_task(room_name)
            self.task = task if task is not None else (saved_task if saved_task else desert_survival_task)
            # Save task if it's new or different
            if task and task != saved_task:
                self.db_manager.save_task(room_name, task)
        else:
            self.task = task if task is not None else desert_survival_task
        
        # Initialize personality
        if personality:
            self.personality = personality
        else:
            # Try to load saved personality for this room
            if room_name:
                saved_personality = self.db_manager.load_persona(room_name)
                self.personality = saved_personality if saved_personality else default_personality
            else:
                self.personality = default_personality
        
        # Get AI nickname if available
        ai_nickname = None
        if room_name:
            # Try to get from database first
            try:
                ai_nickname = self.db_manager.get_user_nickname('assistant')
            except Exception as e:
                logger.debug(f"Could not get AI nickname from database: {str(e)}")
            
            # If not in database, try to get from active_rooms
            if not ai_nickname:
                try:
                    from ..state import active_rooms
                    from ..utils.user_cache import get_ai_nickname
                    if room_name in active_rooms:
                        ai_nickname = get_ai_nickname(active_rooms[room_name])
                except Exception as e:
                    logger.debug(f"Could not get AI nickname from active_rooms: {str(e)}")
            
            if ai_nickname:
                logger.info(f"Using AI nickname: {ai_nickname} for room {room_name}")
        
        # Initialize action manager with personality and AI nickname
        self.action_manager = ActionManager(config, self.personality, ai_nickname=ai_nickname)
        
        # Initialize response generator with personality, task, and AI nickname
        self.response_generator = ResponseGenerator(config, self.personality, self.task, ai_nickname=ai_nickname)
        
        # Load experiment end time if available
        if room_name:
            try:
                room_info = self.db_manager.get_room_info(room_name)
                if room_info and 'end_time' in room_info:
                    self._end_time = float(room_info['end_time'])
                    logger.info(f"Loaded experiment end time: {self._end_time}")
                    # Check if experiment has already ended
                    if time.time() >= self._end_time:
                        logger.info(f"Experiment already ended (end_time: {self._end_time})")
                        self._running = False
            except Exception as e:
                logger.error(f"Error loading experiment end time: {str(e)}")
        
        # Initialize message processor
        self.processor = MessageProcessor(self)
        
        # Start processor and processing loop if experiment hasn't ended
        if self._running:
            self.processor.start()
            self._start_processing_loop()
            logger.info(f"Pipeline initialized and started for room {room_name}")
        else:
            logger.info(f"Pipeline not started - experiment already ended for room {room_name}")

    def _start_processing_loop(self):
        """Start the message processing loop in a new greenlet"""
        def processing_loop():
            logger.info("Starting message processing loop")
            consecutive_errors = 0
            last_successful_process = time.time()
            idle_time = 0  # Track how long we've been idle
            
            while not self._stop_event.is_set():
                try:
                    # Check if experiment has ended
                    if self._end_time:
                        current_time = time.time()
                        if current_time >= self._end_time:
                            # Double check with database before stopping
                            try:
                                if self.room_name:
                                    room_info = self.db_manager.get_room_info(self.room_name)
                                    if room_info and 'end_time' in room_info:
                                        self._end_time = float(room_info['end_time'])
                                        # Only stop if still ended after refresh
                                        if current_time >= self._end_time:
                                            logger.info(f"Experiment time has ended (end_time: {self._end_time}, current: {current_time}), stopping processor")
                                            self.stop()
                                            break
                            except Exception as e:
                                logger.error(f"Error checking experiment end time: {str(e)}")
                    
                    # Get message from queue with timeout
                    try:
                        message, user_profile_dict = self._message_queue.get(timeout=self.QUEUE_TIMEOUT)
                        logger.info(f"Processing message: {message.content[:50]}...")
                        idle_time = 0  # Reset idle time when we get a message
                    except Empty:
                        if self._stop_event.is_set():
                            break
                        idle_time += self.QUEUE_TIMEOUT
                        # Only check health if we've been idle for a while
                        if idle_time >= self.MAX_PROCESS_TIMEOUT:
                            logger.info(f"Processing loop idle for {idle_time} seconds, checking room info...")
                            try:
                                # Refresh end time from database
                                if self.room_name:
                                    room_info = self.db_manager.get_room_info(self.room_name)
                                    if room_info and 'end_time' in room_info:
                                        self._end_time = float(room_info['end_time'])
                                        logger.info(f"Refreshed experiment end time: {self._end_time}")
                            except Exception as e:
                                logger.error(f"Error refreshing room info: {str(e)}")
                            
                            # Only reset if we've had errors
                            if consecutive_errors > 0:
                                self._reset_processing_state()
                                consecutive_errors = 0
                            idle_time = 0
                        gevent.sleep(self.RESPONSE_CHECK_INTERVAL)
                        continue
                        
                    # Process message and get response
                    response = self._process_message_internal(message, user_profile_dict)
                    
                    # Put response in response queue if we got one
                    if response and not self._stop_event.is_set():
                        try:
                            self._response_queue.put(response, timeout=self.QUEUE_TIMEOUT)
                            self._last_response_time = time.time()
                            self._consecutive_interrupts = 0
                            last_successful_process = time.time()
                            consecutive_errors = 0  # Reset error counter on success
                            logger.info(f"Generated response: {response[:50]}...")
                        except gevent.queue.Full:
                            logger.warning("Response queue full, discarding response")
                            
                except Exception as e:
                    if not self._stop_event.is_set():
                        consecutive_errors += 1
                        logger.error(f"Error in processing loop: {str(e)}", exc_info=True)
                        
                        # If we've had too many consecutive errors, reset the processing state
                        if consecutive_errors >= 3:
                            logger.error("Too many consecutive errors, resetting processing state...")
                            self._reset_processing_state()
                            consecutive_errors = 0
                finally:
                    # Ensure we yield control back to the event loop
                    if not self._stop_event.is_set():
                        gevent.idle()
                    
            logger.info("Processing loop stopped")
                    
        # Kill existing greenlet if it exists
        if self._current_greenlet and not self._current_greenlet.dead:
            try:
                self._current_greenlet.kill(block=False, timeout=2)
            except Exception as e:
                logger.error(f"Error killing existing greenlet: {str(e)}")
            
        # Reset state before starting new loop
        self._stop_event.clear()
        self._running = True
        self._last_response_time = 0  # Reset response timer
        self._consecutive_interrupts = 0  # Reset interrupt counter
        self._current_greenlet = gevent.spawn(processing_loop)
        logger.info("Message processing loop started")

    def _reset_processing_state(self):
        """Reset the processing state when encountering issues"""
        try:
            # Clear queues
            while not self._message_queue.empty():
                try:
                    self._message_queue.get_nowait()
                except Empty:
                    pass
            while not self._response_queue.empty():
                try:
                    self._response_queue.get_nowait()
                except Empty:
                    pass
                    
            # Reset counters and timers
            self._consecutive_interrupts = 0
            self._last_response_time = 0
            
            # Only try to save queues if memory manager exists and channel exists
            if hasattr(self, 'memory_manager') and self._running and self.room_name:
                logger.info(f"Attempting to save queues for {self.room_name} during reset (running={self._running})")
                # Check if channel still exists in memory manager
                if self.room_name in self.memory_manager.conversations:
                    # Don't clean up since this is just a reset
                    self.memory_manager.save_all_queues(self.room_name, cleanup=False)
                else:
                    # Try to recreate the channel if it doesn't exist
                    logger.info(f"Recreating channel {self.room_name} during reset")
                    self.memory_manager._get_or_create_channel_queues(self.room_name)
                
            logger.info("Processing state reset completed")
        except Exception as e:
            logger.error(f"Error resetting processing state: {str(e)}", exc_info=True)

    def process_message(self, message_data: Dict, user_profile_dict: Dict[str, str]) -> Optional[str]:
        """Process a message and return a response"""
        try:
            current_time = time.time()
            
            # Check if experiment has ended
            if self._end_time and current_time >= self._end_time:
                logger.info(f"Not processing message - experiment has ended (end_time: {self._end_time})")
                return None
            
            # Convert message_data to Message object if needed
            if isinstance(message_data, Message):
                message = message_data
            else:
                message = self._create_message(message_data)
                
            logger.info(f"Received message to process: {message.content[:50]}...")
            
            # Check if enough time has passed since last response
            if current_time - self._last_response_time < self.MIN_TIME_BETWEEN_RESPONSES:
                logger.info("Skipping message - too soon after last response")
                return None

            # If queue is full, increment interrupts counter
            if not self._message_queue.empty():
                self._consecutive_interrupts += 1
                if self._consecutive_interrupts >= self.MAX_CONSECUTIVE_INTERRUPTS:
                    logger.warning("Maximum consecutive interrupts reached, skipping message")
                    return None
                # Clear the queue to handle the new message
                try:
                    self._message_queue.get_nowait()
                except Empty:
                    pass

            # Put new message in queue
            try:
                self._message_queue.put_nowait((message, user_profile_dict))
                logger.info("Message added to processing queue")
            except gevent.queue.Full:
                logger.warning("Message queue full, skipping message")
                return None

            # Wait for response with periodic checks
            while True:
                # Check experiment end time again
                if self._end_time and time.time() >= self._end_time:
                    logger.info(f"Stopping response wait - experiment has ended (end_time: {self._end_time})")
                    return None
                    
                try:
                    response = self._response_queue.get(timeout=self.RESPONSE_CHECK_INTERVAL)
                    if response:
                        logger.info("Got response from queue")
                        self._last_response_time = time.time()
                        self._consecutive_interrupts = 0
                        return response
                except Empty:
                    # Check if the processing loop is still running
                    if not self._running or (self._current_greenlet and self._current_greenlet.dead):
                        # Only restart if experiment hasn't ended
                        if not self._end_time or time.time() < self._end_time:
                            logger.error("Processing loop not running or dead, restarting...")
                            self._start_processing_loop()
                        else:
                            logger.info(f"Not restarting processing loop - experiment has ended (end_time: {self._end_time})")
                            return None
                    continue

        except Exception as e:
            logger.error(f"Error in process_message: {str(e)}")
            return None

    def _process_message_internal(self, message: Message, user_profile_dict: Dict[str, str]) -> Optional[str]:
        """Internal message processing function"""
        try:
            # Step 1: Add message to memory
            logger.info("Step 1: Adding message to memory")
            self.memory_manager.add_message(message, user_profile_dict)

            # Step 2: Get conversation context
            logger.info("Step 2: Getting conversation context")
            context = self.memory_manager.get_context(message.channel_name)

            # Step 3: Decide whether to respond
            logger.info("Step 3: Deciding whether to respond")
            should_respond = self.action_manager.should_respond(context)
            
            # Step 3.5: Update AI nickname if available (in case it was set after initialization)
            if self.room_name:
                ai_nickname = None
                # Try to get from database first
                try:
                    ai_nickname = self.db_manager.get_user_nickname('assistant')
                except Exception as e:
                    logger.debug(f"Could not get AI nickname from database: {str(e)}")
                
                # If not in database, try to get from active_rooms
                if not ai_nickname:
                    try:
                        from ..state import active_rooms
                        from ..utils.user_cache import get_ai_nickname
                        if self.room_name in active_rooms:
                            ai_nickname = get_ai_nickname(active_rooms[self.room_name])
                    except Exception as e:
                        logger.debug(f"Could not get AI nickname from active_rooms: {str(e)}")
                
                # Update if we found a nickname and it's different
                if ai_nickname:
                    # Update response generator if nickname changed
                    if ai_nickname != self.response_generator.ai_nickname:
                        logger.info(f"Updating AI nickname in ResponseGenerator to: {ai_nickname}")
                        self.response_generator.update_ai_nickname(ai_nickname)
                    
                    # Update action manager if nickname changed
                    if ai_nickname != self.action_manager.ai_nickname:
                        logger.info(f"Updating AI nickname in ActionManager to: {ai_nickname}")
                        self.action_manager.update_ai_nickname(ai_nickname)
            
            # Step 4: Generate response if needed
            response = None
            if should_respond:
                logger.info("Step 4: Generating response")
                response = self.response_generator.generate_response(context, message)
                
                # Step 5: Save response if generated
                if response:
                    logger.info("Step 5: Saving response")
                    try:
                        # Create response message
                        response_msg = Message(
                            user_id='assistant',
                            channel_name=message.channel_name,
                            content=response,
                            ts=time.time(),
                            role='assistant'
                        )
                        
                        # Add response to memory manager
                        self.memory_manager.add_message(response_msg, {
                            'user_id': 'assistant',
                            'name': user_profile_dict.get('ai_nickname', 'AI Assistant'),
                            'room_id': message.channel_name
                        })
                        
                        logger.info(f"Added assistant response to memory: {response[:50]}...")
                    except Exception as e:
                        logger.error(f"Error saving response: {str(e)}", exc_info=True)
                        return None

            return response

        except Exception as e:
            logger.error(f"Error in _process_message_internal: {str(e)}")
            return None

    def _save_response(self, response_content: str, message: Message, user_profile_dict: Dict[str, str]) -> None:
        """Save bot response to databases and memory"""
        try:
            # Create response message
            response_msg = Message(
                user_id='assistant',  # Use consistent ID for AI
                channel_name=message.channel_name,  # Use the same channel_name as the original message
                content=response_content,
                ts=time.time(),  # Use current time instead of message.ts + offset
                role='assistant'
            )
            
            logger.info(f"Saving assistant response to channel: {response_msg.channel_name}")
            
            # Add to memory manager which handles database writes
            self.memory_manager.add_message(response_msg, user_profile_dict)
            
        except Exception as e:
            logger.error(f"Error saving response: {str(e)}", exc_info=True)

    def _get_local_ip(self):
        """Get the local network IP address of the machine."""
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            local_ip = s.getsockname()[0]
            s.close()
            return local_ip
        except Exception as e:
            logger.error(f"Error obtaining local IP: {str(e)}", exc_info=True)
            return "Unable to determine local IP"

    def _create_message(self, message_data: Dict) -> Message:
        """Create a Message object from web message data
        
        Args:
            message_data (Dict): Dictionary containing message data
            
        Returns:
            Message: Created message object
        """
        return Message(
            user_id=message_data.get('user', 'web_user'),
            channel_name=self.room_name if self.room_name else message_data.get('room_id', 'web'),
            content=message_data['text'],
            ts=time.time(),
            role="user"
        )

    def stop(self):
        """Stop the pipeline"""
        logger.info(f"Stopping pipeline for room {self.room_name}")
        self._running = False
        self._stop_event.set()
        
        # Reset timers and counters
        self._last_response_time = 0
        self._consecutive_interrupts = 0
        
        # Kill the greenlet if it exists and isn't already dead
        if self._current_greenlet and not self._current_greenlet.dead:
            try:
                self._current_greenlet.kill(block=False, timeout=2)
            except Exception as e:
                logger.error(f"Error killing greenlet: {str(e)}")
            finally:
                self._current_greenlet = None
            
        # Clear the queues
        while not self._message_queue.empty():
            try:
                self._message_queue.get_nowait()
            except Empty:
                pass
                
        while not self._response_queue.empty():
            try:
                self._response_queue.get_nowait()
            except Empty:
                pass
        
        # Stop memory manager and clean up channel
        if hasattr(self, 'memory_manager') and self.room_name:
            try:
                logger.info(f"Saving final queues for room {self.room_name} before stopping")
                # Only clean up if we're really stopping (not just resetting)
                cleanup = not self._running and not self._current_greenlet
                self.memory_manager.save_all_queues(self.room_name, cleanup=cleanup)
            except Exception as e:
                logger.error(f"Error stopping memory manager: {str(e)}")
            
        logger.info(f"Pipeline stopped for room {self.room_name}") 