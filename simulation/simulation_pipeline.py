import csv
import json
import logging
import time
from typing import Dict, List, Optional, Tuple
from pathlib import Path
import os
import sys

# Set up logging first
logger = logging.getLogger(__name__)

# Add the app directory to the path so we can import from it
app_path = str(Path(__file__).parent.parent / "app")
if app_path not in sys.path:
    sys.path.insert(0, app_path)

# Also add the project root to handle relative imports
project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

try:
    from app.models.models import Message
    from app.models.web_config import WebBotConfig
    from app.services.personality import Personality, default_personality
    from app.services.response_generator import ResponseGenerator
    from app.services.action_manager import ActionManager
    from app.pipelines.pipeline_base import BasePipeline
    logger.info("Successfully imported app modules")
except ImportError as e:
    logger.warning(f"Could not import app modules: {e}")
    logger.warning("Running in demo mode with mock classes")
    
    # Mock classes for demo mode
    class Message:
        def __init__(self, user_id, channel_name, content, ts, role="user"):
            self.user_id = user_id
            self.channel_name = channel_name
            self.content = content
            self.ts = ts
            self.role = role
    
    class WebBotConfig:
        def __init__(self, openai_api_key, chatgpt_model="gpt-4", sqlite_db_name="chat.db"):
            self.openai_api_key = openai_api_key
            self.chatgpt_model = chatgpt_model
            self.sqlite_db_name = sqlite_db_name
        
        @classmethod
        def from_env(cls, env_dict):
            return cls(
                openai_api_key=env_dict.get('OPENAI_API_KEY', ''),
                chatgpt_model=env_dict.get('OPEN_AI_MODEL', 'gpt-4'),
                sqlite_db_name=env_dict.get('SQLITE_DB_NAME', 'chat.db')
            )
    
    class Personality:
        def __init__(self, name, traits, description=""):
            self.name = name
            self.traits = traits
            self.description = description
    
    default_personality = Personality("Default", {})
    
    class ResponseGenerator:
        def __init__(self, config, personality, task):
            self.config = config
            self.personality = personality
            self.task = task
        
        def generate_response(self, context, message):
            return "This is a mock response for demo purposes."
    
    class ActionManager:
        def __init__(self, config, personality):
            self.config = config
            self.personality = personality
        
        def should_respond(self, context):
            return True
    
    class BasePipeline:
        def __init__(self, config):
            self.config = config

logger = logging.getLogger(__name__)

class SimulationPipeline(BasePipeline):
    """
    A simplified pipeline for simulating conversations from CSV data.
    This version inherits from BasePipeline but doesn't require real-time database processes.
    """
    
    def __init__(self, config: WebBotConfig, personality: Optional[Personality] = None, task: str = None):
        """Initialize the simulation pipeline"""
        # Initialize base pipeline
        super().__init__(config)
        
        self.task = task or "You are participating in a team conversation. Be helpful and collaborative."
        
        # Initialize personality
        if personality:
            self.personality = personality
        else:
            self.personality = default_personality
            
        # Initialize managers (override base managers for simulation)
        self.action_manager = ActionManager(config, self.personality)
        self.response_generator = ResponseGenerator(config, self.personality, self.task)
        
        # Conversation state
        self.conversation_history: List[Dict] = []
        self.ai_responses: List[Dict] = []
        
    def _create_message(self, message_data: Dict) -> Message:
        """Create a Message object from simulation message data"""
        return Message(
            user_id=message_data.get('user_id', 'unknown'),
            channel_name='simulation',
            content=message_data.get('content', ''),
            ts=message_data.get('timestamp', time.time()),
            role=message_data.get('role', 'user')
        )
    
    def process_message(self, message_data: Dict, user_profile_dict: Dict[str, str]) -> Optional[str]:
        """Process a message and return a response - simplified for simulation"""
        try:
            # Convert message_data to Message object
            message = self._create_message(message_data)
            
            # Build conversation context
            context = self._build_context(message)
            
            # Decide whether to respond
            should_respond = self.action_manager.should_respond(context)
            
            if should_respond:
                # Generate response
                response = self.response_generator.generate_response(context, message)
                return response
            else:
                logger.info("AI decided not to respond to this message")
                return None
                
        except Exception as e:
            logger.error(f"Error processing message: {str(e)}")
            return None
        
    def load_conversation_from_csv(self, csv_path: str) -> List[Dict]:
        """
        Load conversation data from a CSV file.
        
        Expected CSV format:
        timestamp,user_id,user_name,content,role
        
        Args:
            csv_path: Path to the CSV file
            
        Returns:
            List of conversation messages as dictionaries
        """
        conversation = []
        
        try:
            with open(csv_path, 'r', encoding='utf-8') as file:
                reader = csv.DictReader(file)
                
                for row in reader:
                    # Parse timestamp (assuming it's a float or can be converted)
                    try:
                        ts = float(row.get('timestamp', time.time()))
                    except (ValueError, TypeError):
                        ts = time.time()
                    
                    message = {
                        'timestamp': ts,
                        'user_id': row.get('user_id', 'unknown'),
                        'user_name': row.get('user_name', 'Unknown User'),
                        'content': row.get('content', ''),
                        'role': row.get('role', 'user')
                    }
                    conversation.append(message)
                    
            logger.info(f"Loaded {len(conversation)} messages from {csv_path}")
            return conversation
            
        except Exception as e:
            logger.error(f"Error loading conversation from CSV: {str(e)}")
            return []
    
    def simulate_conversation(self, conversation: List[Dict], ai_insertion_points: Optional[List[int]] = None) -> List[Dict]:
        """
        Simulate the conversation by processing each message as if it arrives in real-time.
        The AI builds context incrementally and decides whether to respond to each message.
        
        Args:
            conversation: List of conversation messages
            ai_insertion_points: List of indices where AI should respond (after that message)
                                 If None, AI responds based on its decision logic for each message
                                 
        Returns:
            Augmented conversation with AI responses inserted
        """
        augmented_conversation = []
        self.conversation_history = []
        
        # Process each message as if it arrives in real-time
        for i, message in enumerate(conversation):
            logger.info(f"Processing message {i}: {message['user_name']} - {message['content'][:50]}...")
            
            # Add the original message to conversation history
            augmented_conversation.append(message)
            self.conversation_history.append(message)
            
            # Check if AI should respond to this message
            should_respond = False
            
            if ai_insertion_points is not None:
                # Use predefined insertion points
                should_respond = i in ai_insertion_points
            else:
                # Use AI decision logic to determine if it should respond
                should_respond = self._should_ai_respond_to_message(message)
            
            if should_respond:
                ai_response = self._generate_ai_response(message)
                if ai_response:
                    # Create AI response message
                    ai_message = {
                        'timestamp': message['timestamp'] + 0.001,  # Slightly after the user message
                        'user_id': 'assistant',
                        'user_name': 'AI Assistant',
                        'content': ai_response,
                        'role': 'assistant',
                        'is_ai_response': True
                    }
                    
                    augmented_conversation.append(ai_message)
                    self.conversation_history.append(ai_message)
                    self.ai_responses.append(ai_message)
                    
                    logger.info(f"AI responded after message {i}: {ai_response[:50]}...")
                else:
                    logger.info(f"AI decided not to respond to message {i}")
            else:
                logger.info(f"AI not responding to message {i} (insertion point logic)")
        
        return augmented_conversation
    
    def _should_ai_respond_to_message(self, message: Dict) -> bool:
        """
        Determine if the AI should respond to a specific message using real-time decision logic.
        
        Args:
            message: The message to evaluate
            
        Returns:
            True if AI should respond, False otherwise
        """
        try:
            # Create a Message object for the current message
            current_message = Message(
                user_id=message['user_id'],
                channel_name='simulation',
                content=message['content'],
                ts=message['timestamp'],
                role=message['role']
            )
            
            # Build conversation context up to this point (excluding the current message)
            context = self._build_context_for_decision(current_message)
            
            # Use the action manager to decide whether to respond
            should_respond = self.action_manager.should_respond(context)
            
            decision_text = "RESPOND" if should_respond else "DON'T RESPOND"
            logger.info(f"AI decision for message {len(self.conversation_history)-1}: {decision_text}")
            return should_respond
                
        except Exception as e:
            logger.error(f"Error in AI decision logic: {str(e)}")
            return False
    
    def _generate_ai_response(self, message: Dict) -> Optional[str]:
        """
        Generate an AI response based on the current conversation context.
        
        Args:
            message: The message that triggered the AI response
            
        Returns:
            Generated AI response text, or None if no response should be generated
        """
        try:
            # Convert message_data to Message object
            current_message = self._create_message(message)
            
            # Build conversation context for response generation
            context = self._build_context(current_message)
            
            # Generate response directly (we already decided to respond)
            response = self.response_generator.generate_response(context, current_message)
            return response
                
        except Exception as e:
            logger.error(f"Error generating AI response: {str(e)}")
            return None
    
    def _build_context_for_decision(self, current_message: Message) -> Dict:
        """
        Build conversation context for decision-making (what the action manager expects).
        
        Args:
            current_message: The current message being processed
            
        Returns:
            Context dictionary in the format expected by the action manager
        """
        # Build context as the action manager expects it
        context = {
            'messages': []
        }
        
        # Add conversation history (excluding the current message)
        for msg in self.conversation_history[:-1]:  # Exclude current message
            context['messages'].append({
                'role': msg['role'],
                'content': msg['content'],
                'user_id': msg['user_id'],
                'name': msg['user_name'],
                'timestamp': msg['timestamp']
            })
        
        # Log the context for debugging
        logger.info(f"=== CONTEXT FOR MESSAGE {len(self.conversation_history)-1} ===")
        logger.info(f"Current message: {current_message.content[:50]}...")
        logger.info(f"Context has {len(context['messages'])} previous messages:")
        for i, msg in enumerate(context['messages']):
            logger.info(f"  {i+1}. {msg['name']}: {msg['content'][:50]}...")
        logger.info("=== END CONTEXT ===")
        
        return context
    
    def _build_context(self, current_message: Message) -> List[Dict]:
        """
        Build conversation context for the AI to use in generating responses.
        
        Args:
            current_message: The current message being processed
            
        Returns:
            List of context messages in the format expected by the response generator
        """
        context = []
        
        # Add conversation history (excluding the current message)
        for msg in self.conversation_history[:-1]:  # Exclude current message
            context.append({
                'role': msg['role'],
                'content': msg['content'],
                'user_id': msg['user_id'],
                'timestamp': msg['timestamp']
            })
        
        return context
    
    def save_simulation_results(self, output_path: str, conversation: List[Dict]) -> None:
        """
        Save the simulation results to a CSV file.
        
        Args:
            output_path: Path where to save the results
            conversation: The augmented conversation to save
        """
        try:
            with open(output_path, 'w', newline='', encoding='utf-8') as file:
                fieldnames = ['timestamp', 'user_id', 'user_name', 'content', 'role', 'is_ai_response']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                
                writer.writeheader()
                for message in conversation:
                    # Ensure all fields are present
                    row = {
                        'timestamp': message.get('timestamp', ''),
                        'user_id': message.get('user_id', ''),
                        'user_name': message.get('user_name', ''),
                        'content': message.get('content', ''),
                        'role': message.get('role', ''),
                        'is_ai_response': message.get('is_ai_response', False)
                    }
                    writer.writerow(row)
            
            logger.info(f"Simulation results saved to {output_path}")
            
        except Exception as e:
            logger.error(f"Error saving simulation results: {str(e)}")
    
    def save_simulation_summary(self, output_path: str) -> None:
        """
        Save a summary of the simulation including statistics.
        
        Args:
            output_path: Path where to save the summary
        """
        try:
            summary = {
                'total_messages': len(self.conversation_history),
                'original_messages': len(self.conversation_history) - len(self.ai_responses),
                'ai_responses': len(self.ai_responses),
                'ai_response_rate': len(self.ai_responses) / max(1, len(self.conversation_history) - len(self.ai_responses)),
                'conversation_duration': self.conversation_history[-1]['timestamp'] - self.conversation_history[0]['timestamp'] if self.conversation_history else 0,
                'ai_responses_details': [
                    {
                        'timestamp': resp['timestamp'],
                        'content': resp['content'][:100] + '...' if len(resp['content']) > 100 else resp['content']
                    }
                    for resp in self.ai_responses
                ]
            }
            
            with open(output_path, 'w', encoding='utf-8') as file:
                json.dump(summary, file, indent=2, default=str)
            
            logger.info(f"Simulation summary saved to {output_path}")
            
        except Exception as e:
            logger.error(f"Error saving simulation summary: {str(e)}")
    
    def get_simulation_stats(self) -> Dict:
        """Get statistics about the simulation run"""
        return {
            'total_messages': len(self.conversation_history),
            'original_messages': len(self.conversation_history) - len(self.ai_responses),
            'ai_responses': len(self.ai_responses),
            'ai_response_rate': len(self.ai_responses) / max(1, len(self.conversation_history) - len(self.ai_responses)),
            'conversation_duration': self.conversation_history[-1]['timestamp'] - self.conversation_history[0]['timestamp'] if self.conversation_history else 0
        }
