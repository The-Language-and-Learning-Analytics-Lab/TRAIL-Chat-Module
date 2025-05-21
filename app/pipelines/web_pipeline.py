import gevent.monkey
# Patch everything before other imports
gevent.monkey.patch_all(thread=True, socket=True)

import logging
import time
from typing import Dict, Optional, Union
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
from gevent.event import Event
from gevent.queue import Queue, Empty
from gevent.greenlet import Greenlet
import os

logger = logging.getLogger(__name__)

def handle_fork():
    """Handle forking by reinitializing gevent"""
    if hasattr(os, 'fork'):
        # Re-initialize gevent after fork
        gevent.reinit()
        # Reset any thread-local storage
        gevent.get_hub().threadpool = None
        logger.info("Reinitialized gevent after fork")

class WebPipeline(BasePipeline):
    # Class-level constants for timing and interruption control
    MAX_PROCESS_TIMEOUT = 15.0  # Maximum seconds to wait for a response (reduced from 30)
    INTERRUPT_WAIT_TIMEOUT = 0.5  # Seconds to wait for interruption (reduced from 1.0)
    MAX_CONSECUTIVE_INTERRUPTS = 3  # Maximum number of consecutive interruptions
    MIN_TIME_BETWEEN_RESPONSES = 0.5  # Minimum seconds between responses (reduced from 1.0)
    QUEUE_TIMEOUT = 2.0  # Seconds to wait for queue operations
    RESPONSE_CHECK_INTERVAL = 0.1  # Seconds between response checks
    
    def __init__(self, config: WebBotConfig, room_name: str = None, task: str = None, personality: Optional[Personality] = None):
        """Initialize the web pipeline with config and optional room name and task"""
        # Handle potential forking
        handle_fork()
        
        self.config = config
        self.room_name = room_name
        self._message_queue = Queue(maxsize=1)  # Queue for handling messages
        self._response_queue = Queue(maxsize=1)  # Queue for responses
        self._current_greenlet = None
        self._last_response_time = 0
        self._consecutive_interrupts = 0
        self._running = True  # Flag to control the processing loop
        
        # Initialize managers
        self.db_manager = DatabaseManager(config)
        
        # Try to load saved task for this room, or use provided/default task
        if room_name:
            saved_task = self.db_manager.load_task(room_name)
            self.task = task if task is not None else (saved_task if saved_task else desert_survival_task)
            # Save task if it's new or different
            if task and task != saved_task:
                self.db_manager.save_task(room_name, task)
        else:
            self.task = task if task is not None else desert_survival_task
            
        # Initialize memory manager
        self.memory_manager = MemoryManager(config)
        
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
        
        # Initialize action manager with personality
        self.action_manager = ActionManager(config, self.personality)
        
        # Initialize response generator with personality and task
        self.response_generator = ResponseGenerator(config, self.personality, self.task)
        
        # Start message processing loop
        self._start_processing_loop()
        logger.info(f"Pipeline initialized for room {room_name}")

    def _start_processing_loop(self):
        """Start the message processing loop in a new greenlet"""
        def processing_loop():
            logger.info("Starting message processing loop")
            consecutive_errors = 0
            last_successful_process = time.time()
            
            while self._running:
                try:
                    # Get message from queue with timeout
                    try:
                        message, user_profile_dict = self._message_queue.get(timeout=self.QUEUE_TIMEOUT)
                        logger.info(f"Processing message: {message.content[:50]}...")
                    except Empty:
                        # Check health of processing loop
                        if time.time() - last_successful_process > self.MAX_PROCESS_TIMEOUT * 2:
                            logger.warning("Processing loop appears stalled, resetting...")
                            self._reset_processing_state()
                            last_successful_process = time.time()
                        gevent.sleep(self.RESPONSE_CHECK_INTERVAL)
                        continue

                    # Process message and get response
                    response = self._process_message_internal(message, user_profile_dict)
                    
                    # Put response in response queue if we got one
                    if response:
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
                    consecutive_errors += 1
                    logger.error(f"Error in processing loop: {str(e)}", exc_info=True)
                    
                    # If we've had too many consecutive errors, reset the processing state
                    if consecutive_errors >= 3:
                        logger.error("Too many consecutive errors, resetting processing state...")
                        self._reset_processing_state()
                        consecutive_errors = 0
                finally:
                    gevent.sleep(0)  # Always yield to other greenlets
                
        # Kill existing greenlet if it exists
        if self._current_greenlet:
            self._current_greenlet.kill()
            
        # Start new processing loop
        self._running = True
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
            
            # Ensure memory manager queues are saved
            if hasattr(self, 'memory_manager'):
                self.memory_manager.save_all_queues(self.room_name)
                
            logger.info("Processing state reset completed")
        except Exception as e:
            logger.error(f"Error resetting processing state: {str(e)}", exc_info=True)

    def process_message(self, message_data: Dict, user_profile_dict: Dict[str, str]) -> Optional[str]:
        """Process a message and return a response"""
        try:
            current_time = time.time()
            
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
            start_time = time.time()
            while time.time() - start_time < self.MAX_PROCESS_TIMEOUT:
                try:
                    response = self._response_queue.get(timeout=self.RESPONSE_CHECK_INTERVAL)
                    logger.info("Got response from queue")
                    return response
                except Empty:
                    # Check if the processing loop is still running
                    if not self._running or (self._current_greenlet and self._current_greenlet.dead):
                        logger.error("Processing loop not running or dead, restarting...")
                        self._start_processing_loop()
                    continue

            logger.warning("Timeout waiting for response")
            return None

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
            if not should_respond:
                return None

            # Step 4: Generate response
            logger.info("Step 4: Generating response")
            response = self.response_generator.generate_response(context, message)

            # Step 5: Save response if generated
            if response:
                logger.info("Step 5: Saving response")
                self._save_response(response, message, user_profile_dict)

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
            
            # Save to database
            self.db_manager.save_message(response_msg)
            
            # Add to memory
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
        logger.info("Stopping pipeline")
        self._running = False
        
        # Kill the greenlet if it exists and isn't already dead
        if self._current_greenlet and not self._current_greenlet.dead:
            try:
                self._current_greenlet.kill()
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
        
        # Stop memory manager
        if hasattr(self, 'memory_manager'):
            self.memory_manager.stop()
            
        logger.info("Pipeline stopped") 