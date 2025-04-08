import logging
import time
from typing import Dict, Optional, Union
from models.models import Message
from models.web_config import WebBotConfig
from pipelines.pipeline_base import BasePipeline
from core.action_manager import ActionManager
from core.personality import Personality, default_personality, generate_random_persona
from core.response_generator import ResponseGenerator
from core.database_manager import DatabaseManager
from core.memory_manager import MemoryManager
from core.document_analyzer import DocumentAnalyzer
from sample_info.tasks import desert_survival_task, NASA_survival_task
import socket
import traceback

logger = logging.getLogger(__name__)

class WebPipeline(BasePipeline):
    def __init__(self, config: WebBotConfig, room_name: str = None, task: str = None):
        """Initialize the web pipeline with config and optional room name and task
        
        Args:
            config (WebBotConfig): Configuration for the web bot
            room_name (str, optional): Name of the chat room. Defaults to None.
            task (str, optional): Task description for the team. Defaults to NASA_survival_task.
        """
        self.config = config
        self.room_name = room_name
        
        # Initialize logger
        self.logger = logging.getLogger(__name__)
        
        # Initialize database manager
        self.db_manager = DatabaseManager(config)
        
        # Try to load saved task for this room, or use provided/default task
        if room_name:
            saved_task = self.db_manager.load_task(room_name)
            self.task = task if task is not None else (saved_task if saved_task else NASA_survival_task)
            # Save task if it's new or different
            if task and task != saved_task:
                self.db_manager.save_task(room_name, task)
        else:
            self.task = task if task is not None else NASA_survival_task
        
        # Try to load saved personality for this room
        if room_name:
            saved_personality = self.db_manager.load_persona(room_name)
            if saved_personality:
                self.personality = saved_personality
            else:
                # Use random personality instead of default
                try:
                    self.personality = generate_random_persona()
                    # Save the random personality to database
                    if self.db_manager:
                        self.db_manager.save_persona(room_name, self.personality)
                except Exception as e:
                    logger.error(f"Error generating random persona: {str(e)}")
                    # Fallback to a basic personality if random generation fails
                    self.personality = Personality(
                        name="AI Teammate",
                        description="A helpful and collaborative AI teammate.",
                        traits={
                            "emotional_stability": {"adjustment": "medium", "self_esteem": "medium"},
                            "extraversion": {"dominance": "medium", "affiliation": "medium", 
                                            "social_perceptiveness": "medium", "expressivity": "medium"},
                            "openness": {"flexibility": "medium"},
                            "agreeableness": {"trust": "medium", "cooperation": "medium"},
                            "conscientiousness": {"dependability": "medium", "achievement": "medium"}
                        },
                        response_characteristics={"response_length": "medium"}
                    )
        else:
            # Use random personality for consistency
            try:
                self.personality = generate_random_persona()
            except Exception as e:
                logger.error(f"Error generating random persona: {str(e)}")
                # Fallback to a basic personality if random generation fails
                self.personality = Personality(
                    name="AI Teammate",
                    description="A helpful and collaborative AI teammate.",
                    traits={
                        "emotional_stability": {"adjustment": "medium", "self_esteem": "medium"},
                        "extraversion": {"dominance": "medium", "affiliation": "medium", 
                                        "social_perceptiveness": "medium", "expressivity": "medium"},
                        "openness": {"flexibility": "medium"},
                        "agreeableness": {"trust": "medium", "cooperation": "medium"},
                        "conscientiousness": {"dependability": "medium", "achievement": "medium"}
                    },
                    response_characteristics={"response_length": "medium"}
                )
        
        # Initialize components
        self.memory_manager = MemoryManager(config)
        self.action_manager = ActionManager(config, self.personality)
        self.response_generator = ResponseGenerator(config, self.personality, self.task)
        
        # Initialize document analyzer with OpenAI API key
        # This now uses LLMCache internally for efficient caching
        self.document_analyzer = DocumentAnalyzer(config.openai_api_key)
        self.logger.info("Initialized DocumentAnalyzer with LLMCache")
        
        # Get local IP for logging
        self.local_ip = self._get_local_ip()
        logger.info(f"Initialized WebPipeline with local IP: {self.local_ip}")

    def _create_message(self, message_data: Dict) -> Message:
        """Create a Message object from a dictionary"""
        return Message(
            user_id=message_data.get('user_id', ''),
            channel_name=message_data.get('channel_name', ''),
            content=message_data.get('content', ''),
            ts=message_data.get('ts', time.time()),
            type=message_data.get('type', 'chat'),
            role=message_data.get('role', 'user')
        )
    
    def process_message(self, message, user_profile_dict, document_content=None):
        """
        Process a message from a user and generate a response if appropriate.
        
        Args:
            message (Message): The message object containing the user's message.
            user_profile_dict (dict): Dictionary containing user profile information.
            document_content (str, optional): The content of the collaborative document, if available.
            
        Returns:
            str or None: The generated response, or None if no response should be generated.
        """
        try:
            # Extract metadata from the message
            metadata = {
                'user_id': message.user_id,
                'channel_name': message.channel_name,
                'ts': message.ts,
                'type': message.type
            }
            
            # Create a Message object if not already one
            if not isinstance(message, Message):
                message = Message(
                    content=message,
                    user_id=user_profile_dict.get('user_id', 'unknown'),
                    channel_name=user_profile_dict.get('room_id', 'unknown'),
                    ts=time.time(),
                    type='chat',
                    role='user'
                )
            
            # Check for \save command
            if message.content.strip().startswith("\\save"):
                # Save the message to the database first
                if self.db_manager:
                    self.db_manager.save_message(message)
                
                # Export chat to CSV
                if self.db_manager:
                    csv_path = self.db_manager.export_chat_to_csv(message.channel_name)
                    if csv_path:
                        return f"Chat history has been exported to CSV file: {csv_path}"
                    else:
                        return "Failed to export chat history. Please try again later."
                else:
                    return "Database manager is not available. Cannot export chat history."
            
            # Save the message to the database
            if self.db_manager:
                self.db_manager.save_message(message)
            
            # Analyze document content if available - do this before getting context
            document_summary = None
            should_reference_document = False
            
            if document_content and self.document_analyzer:
                try:
                    self.logger.info(f"Analyzing document relevance for message: {message.content}")
                    print(document_content)
                    should_reference_document, document_summary = self.document_analyzer.should_reference_document(
                        message.content, document_content
                    )
                    self.logger.info(f"Document reference decision: {should_reference_document}")
                    if should_reference_document:
                        if document_summary:
                            self.logger.info(f"Document summary generated: {len(document_summary)} characters")
                        else:
                            self.logger.warning("Document should be referenced but no summary was generated")
                            # Generate a summary as fallback if the reference check didn't provide one
                            document_summary = self.document_analyzer.generate_document_summary(document_content)
                            self.logger.info(f"Generated fallback document summary: {len(document_summary)} characters")
                except Exception as e:
                    self.logger.error(f"Error analyzing document: {str(e)}")
                    # Continue without document reference in case of error
                    should_reference_document = False
                    document_summary = None
            
            # Get context for response generation (needed for deciding whether to respond)
            context = self._get_context(message, user_profile_dict)
            
            # Add document summary to context if relevant
            if should_reference_document and document_summary:
                context['document_summary'] = document_summary
                self.logger.info("Added document summary to context")
            
            # Decide whether to respond based on context using action manager
            should_respond = True  # Default to responding
            if hasattr(self, 'action_manager') and self.action_manager:
                # Convert context to format expected by action_manager if needed
                if 'messages' in context:
                    action_context = context['messages']
                else:
                    action_context = [{'role': 'user', 'content': message.content}]
                
                should_respond = self.action_manager.should_respond(action_context, message)
                self.logger.info(f"Action manager decision: should_respond = {should_respond}")
            
            # If we shouldn't respond, return None
            if not should_respond:
                self.logger.info("Decided not to respond to this message")
                return None
            
            # Generate a response
            response = self._generate_response(message, context)
            
            # Add document reference marker if the document was referenced
            if should_reference_document and response:
                response = f"[DOCUMENT_REFERENCED]\n{response}"
            
            # Save the response to the database
            if response and self.db_manager:
                response_message = Message(
                    content=response,
                    user_id='ai',
                    channel_name=message.channel_name,
                    ts=time.time(),
                    type='chat',
                    role='assistant'
                )
                self.db_manager.save_message(response_message)
                
                # Also add the response to memory manager
                if hasattr(self, 'memory_manager') and self.memory_manager:
                    self.memory_manager.add_message(response_message, {'user_id': 'ai', 'name': 'AI'})
            
            # Log context history
            if hasattr(self, 'context_history') and self.context_history is not None:
                self.context_history.append({
                    'message': message.content,
                    'response': response,
                    'context': context
                })
            
            return response
        
        except Exception as e:
            self.logger.exception(f"Error processing message: {e}")
            return "I'm sorry, I encountered an error while processing your message."
    
    def _save_response(self, response_content: str, message: Message, user_profile_dict: Dict[str, str]) -> None:
        """Save bot response to databases and memory"""
        try:
            # Create response message
            response_msg = Message(
                user_id="assistant",
                channel_name=message.channel_name,  # Use the same channel_name as the original message
                content=response_content,
                ts=time.time(),  # Use current time instead of message.ts + offset
                role="assistant"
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

    def _get_context(self, message, user_profile_dict):
        """
        Get context for response generation.
        
        Args:
            message (Message): The message object.
            user_profile_dict (dict): Dictionary containing user profile information.
            
        Returns:
            dict: Context for response generation.
        """
        try:
            # Add the message to memory manager if available
            if hasattr(self, 'memory_manager') and self.memory_manager:
                self.memory_manager.add_message(message, user_profile_dict)
                context = self.memory_manager.get_context(message.channel_name)
                self.logger.info(f"Retrieved context from memory manager: {len(context)} messages")
                return {'messages': context}
            
            # If no memory manager, create a simple context
            return {
                'messages': [
                    {
                        'role': 'user',
                        'content': message.content
                    }
                ],
                'user_profile': user_profile_dict
            }
        except Exception as e:
            self.logger.exception(f"Error getting context: {e}")
            # Return a minimal context if there's an error
            return {
                'messages': [
                    {
                        'role': 'user',
                        'content': message.content
                    }
                ]
            }

    def _generate_response(self, message, context):
        """
        Generate a response based on the message and context.
        
        Args:
            message (Message): The message object.
            context (dict): Context for response generation.
            
        Returns:
            str or None: The generated response, or None if no response should be generated.
        """
        try:
            # Use response generator if available
            if hasattr(self, 'response_generator') and self.response_generator:
                # Check if context has messages in the expected format
                if 'messages' in context:
                    # Log the context messages for debugging
                    self.logger.info(f"Generating response with {len(context['messages'])} context messages")
                    for i, ctx_msg in enumerate(context['messages']):
                        self.logger.debug(f"Context message {i}: role={ctx_msg.get('role')}, content={ctx_msg.get('content')[:30]}...")
                    
                    # If we have a document summary, add it as a user message before the last user message
                    if 'document_summary' in context:
                        # Find the last user message index
                        user_msg_index = -1
                        for i, msg in enumerate(context['messages']):
                            if msg.get('role') == 'user':
                                user_msg_index = i
                        
                        # Insert document summary before the user message
                        if user_msg_index >= 0:
                            doc_msg = {
                                'role': 'user',
                                'content': f"Here's the current content of our team's solution document that might be relevant to my question: {context['document_summary']}"
                            }
                            context['messages'].insert(user_msg_index, doc_msg)
                            self.logger.info("Added document summary as user message in context")
                    
                    response = self.response_generator.generate_response(context['messages'], message)
                else:
                    # Convert context to messages format if needed
                    messages = []
                    
                    # The system prompt should remain as it was before
                    # The response generator will handle adding the base system prompt with personality
                    
                    # Add document summary as a user message if available
                    if 'document_summary' in context:
                        doc_msg = {
                            'role': 'user',
                            'content': f"Here's the current content of our team's solution document that might be relevant to my question: {context['document_summary']}"
                        }
                        messages.append(doc_msg)
                        self.logger.info("Added document summary as user message")
                    
                    # Add the user message
                    messages.append({'role': 'user', 'content': message.content})
                    
                    self.logger.info(f"Generating response with {len(messages)} constructed messages")
                    response = self.response_generator.generate_response(messages, message)
                
                self.logger.info(f"Generated response using response generator: {len(response) if response else 0} characters")
                return response
            
            # If no response generator, use a simple response
            self.logger.warning("No response generator available, using default response")
            return "I've received your message, but I'm not configured to generate a proper response yet."
            
        except Exception as e:
            self.logger.exception(f"Error generating response: {e}")
            return "I'm sorry, I encountered an error while generating a response." 