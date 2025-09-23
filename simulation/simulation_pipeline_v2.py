import csv
import json
import logging
import time
import os
import sys
from typing import Dict, List, Optional, Tuple
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed

# Set up logging first
logger = logging.getLogger(__name__)

# Add the app directory to the path so we can import from it
app_path = str(Path(__file__).parent.parent / "app")
if app_path not in sys.path:
    sys.path.insert(0, app_path)

# Import simulation services
from services.memory_manager import SimulationMemoryManager, SimulationConfig
from services.response_generator import SimulationResponseGenerator
from services.action_manager import SimulationActionManager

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
    from app.services.database_manager import DatabaseManager
    from app.services.memory_manager import MemoryManager
    from app.utils.llm_cache import LLMCache
    from app.sample_info.tasks import desert_survival_task
    # Import PersonalityGenerator from persona_test
    import sys
    persona_test_path = str(Path(__file__).parent.parent / "persona_test" / "src")
    if persona_test_path not in sys.path:
        sys.path.insert(0, persona_test_path)
    from persona_test.src.app.services.personality_generator import PersonalityGenerator
    
    # Create a no-cache wrapper for ActionManager
    class NoCacheWrapper:
        """Wrapper to bypass LLM cache for ActionManager"""
        def __init__(self, config):
            self.config = config
            self.client = OpenAI(api_key=config.openai_api_key)
        
        def generate_response(self, messages, cache_type=None, temperature=None):
            """Direct API call without cache - returns same format as LLMCache"""
            response = self.client.chat.completions.create(
                model=self.config.chatgpt_model,
                messages=messages,
                temperature=temperature or 0.5
            )
            return response.choices[0].message.content.strip()

    # SimulationResponseGenerator is now imported from services.response_generator
    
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
    
    class PersonalityGenerator:
        def __init__(self):
            self.traits = ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]
            self.levels = ["high", "medium", "low"]
        
        def generate_single_high_combinations(self):
            """Generate combinations with one trait high and rest medium"""
            combinations = []
            for trait in self.traits:
                personality = {t: "medium" for t in self.traits}
                personality[trait] = "high"
                combinations.append(personality)
            return combinations
        
        def generate_zero_shot_prompt(self, personality):
            """Generate zero-shot prompt for personality"""
            personality_list = [f"{level} {trait}" for trait, level in personality.items()]
            personality_str = ", ".join(personality_list)
            return f"You have the following personality: {personality_str}."

# SimulationConfig is now imported from services.memory_manager

# SimulationMemoryManager is now imported from services.memory_manager

class SimulationPipeline(BasePipeline):
    """
    A simulation pipeline that closely mimics the WebPipeline structure.
    Processes CSV conversation data as if it were real-time messages.
    """
    
    def __init__(self, config: SimulationConfig):
        """Initialize the simulation pipeline"""
        # Initialize base pipeline
        super().__init__(config)
        
        self.config = config
        
        # Initialize task
        self.task = config.task if config.task else desert_survival_task
        
        # Initialize personality
        if config.personality:
            self.personality = config.personality
        else:
            self.personality = default_personality
        
        # Initialize managers (similar to web pipeline)
        self.db_manager = DatabaseManager(config)
        self.memory_manager = SimulationMemoryManager(config, config.conversation_id, self.personality)
        
        # Initialize decision tracking
        self.decision_log = []
        
        # Create ActionManager with separate cache directory for simulation
        action_manager_config = WebBotConfig(
            openai_api_key=config.openai_api_key,
            chatgpt_model=config.chatgpt_model,
            sqlite_db_name=config.simulation_db_name
        )
        base_action_manager = ActionManager(action_manager_config, self.personality)
        
        # Wrap with simulation action manager for custom prompts
        self.action_manager = SimulationActionManager(
            base_action_manager, 
            custom_prompt=config.action_manager_prompt
        )
        
        # Set up caching based on config
        if config.disable_cache:
            # Use no-cache wrapper for ActionManager
            try:
                self.action_manager.action_manager.llm_cache = NoCacheWrapper(action_manager_config)
            except NameError:
                # Fallback: create a simple no-cache wrapper
                class SimpleNoCache:
                    def __init__(self, config):
                        from openai import OpenAI
                        self.client = OpenAI(api_key=config.openai_api_key)
                        self.config = config
                    
                    def generate_response(self, messages, cache_type=None, temperature=None):
                        response = self.client.chat.completions.create(
                            model=self.config.chatgpt_model,
                            messages=messages,
                        )
                        return response.choices[0].message.content.strip()
                
                self.action_manager.action_manager.llm_cache = SimpleNoCache(action_manager_config)
        else:
            # Override the cache directory to be conversation-specific
            cache_path = os.path.join(os.getcwd(), "cache", "decisions", config.conversation_id)
            self.action_manager.action_manager.llm_cache = LLMCache(cache_dir=cache_path)
        
        # Use simulation-specific response generator with configurable options
        try:
            self.response_generator = SimulationResponseGenerator(
                config, 
                self.personality, 
                self.task,
                base_prompt=config.base_prompt,
                disable_cache=config.disable_cache
            )
        except NameError:
            # Fallback to regular ResponseGenerator if SimulationResponseGenerator not available
            self.response_generator = ResponseGenerator(config, self.personality, self.task)
        
        # Simulation state
        self.conversation_history: List[Dict] = []
        self.ai_responses: List[Dict] = []
        self.processed_messages: List[Message] = []
        
        logger.info("Simulation pipeline initialized")
    
    def _create_message(self, message_data: Dict) -> Message:
        """Create a Message object from simulation message data"""
        return Message(
            user_id=message_data.get('user_id', 'unknown'),
            channel_name="simulation",  # Fixed channel name for simulation
            content=message_data.get('content', ''),
            ts=message_data.get('timestamp', time.time()),
            role=message_data.get('role', 'user')
        )
    
    def _process_message_internal(self, message: Message, user_profile_dict: Dict[str, str]) -> Optional[str]:
        """
        Internal message processing function that mimics web pipeline's _process_message_internal
        """
        try:
            # Reduced logging - removed step-by-step logs
            self.memory_manager.add_message(message, user_profile_dict)
            context = self.memory_manager.get_context()
            should_respond = self.action_manager.should_respond(context)
            
            # Decision logging is now handled in the main simulation loop
            
            # Reduced logging - removed step-by-step logs
            response = None
            if should_respond:
                response = self.response_generator.generate_response(context, message, user_profile_dict)
                
                if response:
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
                        
                        logger.info(f"Added assistant response to simulation memory: {response[:50]}...")
                    except Exception as e:
                        logger.error(f"Error saving response: {str(e)}", exc_info=True)
                        return None

            return response

        except Exception as e:
            logger.error(f"Error in _process_message_internal: {str(e)}")
            return None
    
    def process_message(self, message_data: Dict, user_profile_dict: Dict[str, str]) -> Optional[str]:
        """
        Process a message and return a response - mimics web pipeline's process_message
        """
        try:
            # Convert message_data to Message object
            message = self._create_message(message_data)
            
            logger.info(f"Processing simulation message: {message.content[:50]}...")
            
            # Process message using internal method (similar to web pipeline)
            response = self._process_message_internal(message, user_profile_dict)
            
            # Store processed message
            self.processed_messages.append(message)
            
            return response
                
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
        This mimics the web pipeline's real-time message processing.
        
        Args:
            conversation: List of conversation messages
            ai_insertion_points: List of indices where AI should respond (after that message)
                                 If None, AI responds based on its decision logic for each message
                                 
        Returns:
            Augmented conversation with AI responses inserted
        """
        augmented_conversation = []
        self.conversation_history = []
        self.ai_responses = []
        
        logger.info(f"Starting conversation simulation with {len(conversation)} messages")
        logger.info(f"=== SIMULATION CONFIGURATION ===")
        logger.info(f"Action manager prompt: {getattr(self.action_manager, 'custom_prompt', 'DEFAULT')}")
        logger.info(f"AI insertion points: {ai_insertion_points}")
        
        # Process each message as if it arrives in real-time (like web pipeline)
        for i, message in enumerate(conversation):
            # Only log every 10th message for progress tracking
            if i % 10 == 0 or i == len(conversation) - 1:
                logger.info(f"Processing message {i+1}/{len(conversation)} - {message.get('user_name', 'Unknown')}")
            
            # Add the original message to conversation history
            augmented_conversation.append(message)
            self.conversation_history.append(message)
            
            # Create user profile for this message
            user_profile = {
                'user_id': message['user_id'],
                'name': message['user_name'],
                'room_id': 'simulation'
            }
            
            # Check if AI should respond to this message
            should_respond = False
            
            if ai_insertion_points is not None:
                # Use predefined insertion points
                should_respond = i in ai_insertion_points
                decision_text = "RESPOND" if should_respond else "DON'T RESPOND"
                logger.info(f"Using insertion point logic: {decision_text}")
            else:
                # Use AI decision logic to determine if it should respond (like web pipeline)
                should_respond = self._should_ai_respond_to_message(message)
                
                # Log decision for analysis (regardless of whether AI responds or not)
                decision_entry = {
                    'message_index': i,
                    'message_content': message.get('content', '')[:100] + "..." if len(message.get('content', '')) > 100 else message.get('content', ''),
                    'message_sender': message.get('user_name', 'Unknown'),
                    'should_respond': should_respond,
                    'timestamp': time.time(),
                    'context_message_count': len(self.memory_manager.get_context().get('messages', [])),
                    'personality': self.personality.name if hasattr(self.personality, 'name') else 'default'
                }
                
                # Try to get decision reason from action manager if available
                if hasattr(self.action_manager, 'last_decision_reason'):
                    decision_entry['decision_reason'] = self.action_manager.last_decision_reason
                
                self.decision_log.append(decision_entry)
            
            if should_respond:
                # Generate AI response using the same process as web pipeline
                ai_response = self._generate_ai_response(message, user_profile)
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
                    
                    # Reduced logging - only log response count, not content
                    logger.info(f"AI responded (response #{len(self.ai_responses)})")
                # Reduced logging - don't log every non-response
        
        # Generate final memory from any remaining messages
        logger.info("Generating final memory from remaining conversation...")
        self.memory_manager.generate_final_memory()
        
        logger.info(f"Simulation completed: {len(self.ai_responses)} AI responses generated")
        return augmented_conversation
    
    def _should_ai_respond_to_message(self, message: Dict) -> bool:
        """
        Determine if the AI should respond to a specific message using real-time decision logic.
        This mimics the web pipeline's decision-making process.
        """
        try:
            # Create a Message object for the current message
            current_message = Message(
                user_id=message['user_id'],
                channel_name="simulation",
                content=message['content'],
                ts=message['timestamp'],
                role=message['role']
            )
            
            # Create user profile for the message
            user_profile = {
                'name': message.get('user_name', 'Unknown'),
                'user_id': message['user_id']
            }
            
            # Add message to memory FIRST (like web pipeline)
            self.memory_manager.add_message(current_message, user_profile)
            
            # Get current conversation context AFTER adding message (like web pipeline)
            context = self.memory_manager.get_context()
            
            # Use the action manager to decide whether to respond (like web pipeline)
            # Reduced logging - only log decisions, not every call
            
            should_respond = self.action_manager.should_respond(context)
            
            # Only log when AI decides to respond (more interesting events)
            if should_respond:
                logger.info(f"AI responding to message {len(self.conversation_history)-1}")
                if hasattr(self.action_manager, 'last_decision_reason'):
                    logger.info(f"Reason: {self.action_manager.last_decision_reason}")
                
            return should_respond
                
        except Exception as e:
            logger.error(f"Error in AI decision logic: {str(e)}")
            return False
    
    def _generate_ai_response(self, message: Dict, user_profile: Dict[str, str]) -> Optional[str]:
        """
        Generate an AI response based on the current conversation context.
        This mimics the web pipeline's response generation process.
        """
        try:
            # Convert message_data to Message object
            current_message = self._create_message(message)
            
            # Process message using the same method as web pipeline
            response = self._process_message_internal(current_message, user_profile)
            return response
                
        except Exception as e:
            logger.error(f"Error generating AI response: {str(e)}")
            return None
    
    def save_simulation_results(self, output_path: str, conversation: List[Dict]) -> None:
        """
        Save the simulation results to a CSV file.
        
        Args:
            output_path: Path where to save the results
            conversation: The augmented conversation to save
        """
        try:
            # Ensure output directory exists
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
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
            # Ensure output directory exists
            os.makedirs(os.path.dirname(output_path), exist_ok=True)
            
            summary = {
                'total_messages': len(self.conversation_history),
                'original_messages': len(self.conversation_history) - len(self.ai_responses),
                'ai_responses': len(self.ai_responses),
                'ai_response_rate': len(self.ai_responses) / max(1, len(self.conversation_history) - len(self.ai_responses)),
                'conversation_duration': self.conversation_history[-1]['timestamp'] - self.conversation_history[0]['timestamp'] if self.conversation_history else 0,
                'personality': self.personality.name if hasattr(self.personality, 'name') else 'Unknown',
                'task': self.task[:100] + '...' if len(self.task) > 100 else self.task,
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
            'conversation_duration': self.conversation_history[-1]['timestamp'] - self.conversation_history[0]['timestamp'] if self.conversation_history else 0,
            'personality': self.personality.name if hasattr(self.personality, 'name') else 'Unknown'
        }
    
    def stop(self):
        """Stop the simulation pipeline (for compatibility with web pipeline)"""
        logger.info("Stopping simulation pipeline")
        # In simulation, we don't need complex cleanup like web pipeline
        # This method exists for compatibility


def parse_w3_timestamp(timestamp_str: str) -> float:
    """Parse W3 timestamp format (M/D/YY H:MM) to Unix timestamp"""
    try:
        # Parse format like "11/9/11 13:29"
        dt = datetime.strptime(timestamp_str, "%m/%d/%y %H:%M")
        return dt.timestamp()
    except ValueError:
        logger.warning(f"Could not parse timestamp: {timestamp_str}, using current time")
        return time.time()


def load_w3_data_from_csv(csv_path: str) -> Dict[int, List[Dict]]:
    """
    Load W3 chat data from CSV and group by chat_room_id, sorted by chat_time.
    
    Args:
        csv_path: Path to the W3 CSV file
        
    Returns:
        Dictionary mapping chat_room_id to list of messages sorted by time
    """
    conversations = defaultdict(list)
    
    try:
        with open(csv_path, 'r', encoding='utf-8') as file:
            reader = csv.DictReader(file)
            
            for row in reader:
                # Parse timestamp
                timestamp = parse_w3_timestamp(row['chat_time'])
                
                # Create message in simulation format
                message = {
                    'timestamp': timestamp,
                    'user_id': row['person_id'],
                    'user_name': row['person_eid'],  # Using person_eid as name
                    'content': row['chat_text'],
                    'role': 'user',
                    'chat_room_id': int(row['chat_room_id']),
                    'person_uin': row['person_uin'],
                    'chat_room_start': row['chat_room_start'],
                    'chat_room_end': row['chat_room_end']
                }
                
                conversations[int(row['chat_room_id'])].append(message)
        
        # Sort each conversation by timestamp
        for room_id in conversations:
            conversations[room_id].sort(key=lambda x: x['timestamp'])
        
        logger.info(f"Loaded {len(conversations)} conversations from {csv_path}")
        for room_id, messages in conversations.items():
            logger.info(f"  Room {room_id}: {len(messages)} messages")
        
        return dict(conversations)
        
    except Exception as e:
        logger.error(f"Error loading W3 data from CSV: {str(e)}")
        return {}


def convert_w3_to_simulation_format(w3_messages: List[Dict]) -> List[Dict]:
    """
    Convert W3 message format to simulation pipeline format.
    
    Args:
        w3_messages: List of messages in W3 format
        
    Returns:
        List of messages in simulation format
    """
    simulation_messages = []
    
    for msg in w3_messages:
        simulation_msg = {
            'timestamp': msg['timestamp'],
            'user_id': msg['user_id'],
            'user_name': msg['user_name'],
            'content': msg['content'],
            'role': msg['role']
        }
        simulation_messages.append(simulation_msg)
    
    return simulation_messages


def simulate_multiple_conversations(
    conversations: Dict[int, List[Dict]], 
    config: SimulationConfig,
    ai_insertion_points: Optional[Dict[int, List[int]]] = None,
    max_conversations: Optional[int] = None
) -> Dict[int, Dict]:
    """
    Simulate multiple conversations from grouped W3 data.
    
    Args:
        conversations: Dictionary mapping room_id to list of W3 messages
        config: Simulation configuration
        ai_insertion_points: Optional dict mapping room_id to list of insertion points
        max_conversations: Optional limit on number of conversations to process
        
    Returns:
        Dictionary mapping room_id to simulation results
    """
    results = {}
    processed_count = 0
    
    for room_id, w3_messages in conversations.items():
        if max_conversations and processed_count >= max_conversations:
            break
            
        logger.info(f"=== Simulating conversation {room_id} with {len(w3_messages)} messages ===")
        
        try:
            # Convert to simulation format
            simulation_messages = convert_w3_to_simulation_format(w3_messages)
            
            # Create conversation-specific config
            room_config = SimulationConfig(
                openai_api_key=config.openai_api_key,
                chatgpt_model=config.chatgpt_model,
                simulation_db_name=config.simulation_db_name,
                cache_dir=config.cache_dir,
                output_dir=config.output_dir,
                task=config.task,
                personality=config.personality,
                conversation_id=f"room_{room_id}"
            )
            
            # Create pipeline for this conversation
            pipeline = SimulationPipeline(room_config)
            
            # Get insertion points for this room (if specified)
            room_insertion_points = None
            if ai_insertion_points and room_id in ai_insertion_points:
                room_insertion_points = ai_insertion_points[room_id]
            
            # Run simulation
            augmented_conversation = pipeline.simulate_conversation(
                conversation=simulation_messages,
                ai_insertion_points=room_insertion_points
            )
            
            # Get statistics
            stats = pipeline.get_simulation_stats()
            
            # Store results
            results[room_id] = {
                'original_messages': len(w3_messages),
                'augmented_conversation': augmented_conversation,
                'stats': stats,
                'pipeline': pipeline
            }
            
            logger.info(f"Completed conversation {room_id}: {stats['ai_responses']} AI responses")
            processed_count += 1
            
        except Exception as e:
            logger.error(f"Error simulating conversation {room_id}: {str(e)}")
            results[room_id] = {
                'error': str(e),
                'original_messages': len(w3_messages)
            }
    
    logger.info(f"Completed {processed_count} conversation simulations")
    return results


def save_batch_simulation_results(results: Dict[int, Dict], output_dir: str) -> None:
    """
    Save results from multiple conversation simulations.
    
    Args:
        results: Results from simulate_multiple_conversations
        output_dir: Directory to save results
    """
    try:
        os.makedirs(output_dir, exist_ok=True)
        
        # Save individual conversation results
        for room_id, result in results.items():
            if 'error' in result:
                continue
                
            # Save augmented conversation
            conversation_file = os.path.join(output_dir, f"conversation_{room_id}_augmented.csv")
            result['pipeline'].save_simulation_results(conversation_file, result['augmented_conversation'])
            
            # Save summary
            summary_file = os.path.join(output_dir, f"conversation_{room_id}_summary.json")
            result['pipeline'].save_simulation_summary(summary_file)
        
        # Save batch summary
        batch_summary = {
            'total_conversations': len(results),
            'successful_conversations': len([r for r in results.values() if 'error' not in r]),
            'failed_conversations': len([r for r in results.values() if 'error' in r]),
            'conversation_details': {
                str(room_id): {
                    'original_messages': result.get('original_messages', 0),
                    'ai_responses': result.get('stats', {}).get('ai_responses', 0),
                    'ai_response_rate': result.get('stats', {}).get('ai_response_rate', 0),
                    'error': result.get('error', None)
                }
                for room_id, result in results.items()
            }
        }
        
        batch_summary_file = os.path.join(output_dir, "batch_simulation_summary.json")
        with open(batch_summary_file, 'w', encoding='utf-8') as f:
            json.dump(batch_summary, f, indent=2, default=str)
        
        logger.info(f"Batch simulation results saved to {output_dir}")
        
    except Exception as e:
        logger.error(f"Error saving batch simulation results: {str(e)}")


def generate_single_high_personality_combinations() -> List[Dict[str, str]]:
    """
    Generate personality combinations with one trait set to high and the rest to medium.
    This creates 5 combinations: one for each Big Five trait.
    
    Returns:
        List of personality dictionaries
    """
    traits = ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]
    combinations = []
    
    for trait in traits:
        personality = {t: "medium" for t in traits}
        personality[trait] = "high"
        combinations.append(personality)
    
    return combinations


def test_single_conversation_with_personalities(
    conversation: List[Dict],
    config: SimulationConfig,
    ai_insertion_points: Optional[List[int]] = None
) -> Dict[str, Dict]:
    """
    Test a single conversation with different personality combinations.
    Each personality has one trait set to high and the rest to medium.
    
    Args:
        conversation: List of messages in simulation format
        config: Base simulation configuration
        ai_insertion_points: Optional list of message indices where AI should respond
        
    Returns:
        Dictionary mapping personality names to simulation results
    """
    # Generate personality combinations
    personality_combinations = generate_single_high_personality_combinations()
    
    # Initialize personality generator
    personality_generator = PersonalityGenerator()
    
    results = {}
    
    for i, personality in enumerate(personality_combinations):
        # Get the high trait name for labeling
        high_trait = [trait for trait, level in personality.items() if level == "high"][0]
        personality_name = f"high_{high_trait}"
        
        logger.info(f"=== Testing personality: {personality_name} ===")
        logger.info(f"Personality: {personality}")
        
        try:
            # Create conversation-specific config
            personality_config = SimulationConfig(
                openai_api_key=config.openai_api_key,
                chatgpt_model=config.chatgpt_model,
                simulation_db_name=config.simulation_db_name,
                cache_dir=config.cache_dir,
                output_dir=config.output_dir,
                task=config.task,
                personality=None,  # We'll set this manually
                conversation_id=f"personality_test_{personality_name}",
                action_manager_prompt=config.action_manager_prompt  # Pass through the action manager prompt
            )
            
            # Create a custom personality object with the zero-shot prompt
            zero_shot_prompt = personality_generator.generate_zero_shot_prompt(personality)
            custom_personality = Personality(
                name=personality_name,
                traits=personality,
                description=zero_shot_prompt
            )
            
            # Update the config with the custom personality
            personality_config.personality = custom_personality
            
            # Create pipeline for this personality
            pipeline = SimulationPipeline(personality_config)
            
            # Run simulation
            augmented_conversation = pipeline.simulate_conversation(
                conversation=conversation,
                ai_insertion_points=ai_insertion_points
            )
            
            # Get statistics
            stats = pipeline.get_simulation_stats()
            
            # Store results
            results[personality_name] = {
                'personality': personality,
                'zero_shot_prompt': zero_shot_prompt,
                'augmented_conversation': augmented_conversation,
                'stats': stats,
                'pipeline': pipeline
            }
            
            logger.info(f"Completed {personality_name}: {stats['ai_responses']} AI responses")
            
        except Exception as e:
            logger.error(f"Error testing personality {personality_name}: {str(e)}")
            results[personality_name] = {
                'personality': personality,
                'error': str(e)
            }
    
    logger.info(f"Completed personality testing for {len(personality_combinations)} combinations")
    return results


def save_personality_test_results(results: Dict[str, Dict], output_dir: str, conversation_id: str = "test") -> None:
    """
    Save results from personality testing with separate run folders and decision tracking.
    
    Args:
        results: Results from test_single_conversation_with_personalities
        output_dir: Directory to save results
        conversation_id: Identifier for this conversation test
    """
    try:
        # Create timestamped run folder
        from datetime import datetime
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        run_folder = f"run_{timestamp}_{conversation_id}"
        full_output_dir = os.path.join(output_dir, run_folder)
        os.makedirs(full_output_dir, exist_ok=True)
        
        # Save individual personality results
        for personality_name, result in results.items():
            if 'error' in result:
                continue
                
            # Create personality-specific subfolder
            personality_dir = os.path.join(full_output_dir, personality_name)
            os.makedirs(personality_dir, exist_ok=True)
                
            # Save augmented conversation
            conversation_file = os.path.join(personality_dir, f"{conversation_id}_{personality_name}_augmented.csv")
            result['pipeline'].save_simulation_results(conversation_file, result['augmented_conversation'])
            
            # Save summary
            summary_file = os.path.join(personality_dir, f"{conversation_id}_{personality_name}_summary.json")
            result['pipeline'].save_simulation_summary(summary_file)
            
            # Save decision tracking if available
            if hasattr(result['pipeline'], 'decision_log') and result['pipeline'].decision_log:
                decision_file = os.path.join(personality_dir, f"{conversation_id}_{personality_name}_decisions.json")
                with open(decision_file, 'w') as f:
                    json.dump(result['pipeline'].decision_log, f, indent=2)
            
            # Save long-term memories if available
            if hasattr(result['pipeline'], 'memory_manager') and result['pipeline'].memory_manager:
                memories_file = os.path.join(personality_dir, f"{conversation_id}_{personality_name}_memories.json")
                result['pipeline'].memory_manager.save_long_term_memories(memories_file)
        
        # Save personality comparison summary
        comparison_summary = {
            'conversation_id': conversation_id,
            'total_personalities_tested': len(results),
            'successful_tests': len([r for r in results.values() if 'error' not in r]),
            'failed_tests': len([r for r in results.values() if 'error' in r]),
            'personality_results': {
                personality_name: {
                    'personality': result.get('personality', {}),
                    'zero_shot_prompt': result.get('zero_shot_prompt', ''),
                    'ai_responses': result.get('stats', {}).get('ai_responses', 0),
                    'ai_response_rate': result.get('stats', {}).get('ai_response_rate', 0),
                    'error': result.get('error', None)
                }
                for personality_name, result in results.items()
            }
        }
        
        comparison_file = os.path.join(full_output_dir, f"{conversation_id}_personality_comparison.json")
        with open(comparison_file, 'w', encoding='utf-8') as f:
            json.dump(comparison_summary, f, indent=2, default=str)
        
        logger.info(f"Personality test results saved to {output_dir}")
        
    except Exception as e:
        logger.error(f"Error saving personality test results: {str(e)}")


def run_personality_test_on_w3_conversation(
    csv_path: str,
    room_id: int,
    config: SimulationConfig,
    ai_insertion_points: Optional[List[int]] = None,
    output_dir: str = "output_v2/personality_tests",
    preloaded_data: Optional[Dict] = None
) -> Dict[str, Dict]:
    """
    Run personality testing on a specific W3 conversation.
    
    Args:
        csv_path: Path to W3 CSV file
        room_id: Specific chat room ID to test
        config: Simulation configuration
        ai_insertion_points: Optional AI insertion points
        output_dir: Output directory for results
        preloaded_data: Optional pre-loaded conversation data (for testing with limited messages)
        
    Returns:
        Results from personality testing
    """
    logger.info(f"Loading W3 data and testing room {room_id}")
    
    # Use preloaded data if provided, otherwise load from CSV
    if preloaded_data is not None:
        logger.info("Using preloaded conversation data")
        conversations = preloaded_data
    else:
        # Load W3 data
        conversations = load_w3_data_from_csv(csv_path)
    
    if room_id not in conversations:
        logger.error(f"Room {room_id} not found in conversations")
        return {}
    
    # Get the conversation
    w3_messages = conversations[room_id]
    logger.info(f"Found conversation {room_id} with {len(w3_messages)} messages")
    
    # Convert to simulation format
    simulation_messages = convert_w3_to_simulation_format(w3_messages)
    
    # Run personality tests
    results = test_single_conversation_with_personalities(
        conversation=simulation_messages,
        config=config,
        ai_insertion_points=ai_insertion_points
    )
    
    # Save results
    save_personality_test_results(results, output_dir, f"room_{room_id}")
    
    return results


def run_personality_test_on_w3_conversation_parallel(
    csv_path: str,
    room_id: int,
    config: SimulationConfig,
    ai_insertion_points: Optional[List[int]] = None,
    output_dir: str = "output_v2/personality_tests",
    preloaded_data: Optional[Dict] = None,
    max_workers: int = 3  # Limit concurrent workers to avoid API rate limits
) -> Dict[str, Dict]:
    """
    Run personality testing on a specific W3 conversation in parallel.
    
    Args:
        csv_path: Path to W3 CSV file
        room_id: Specific chat room ID to test
        config: Simulation configuration
        ai_insertion_points: Optional AI insertion points
        output_dir: Output directory for results
        preloaded_data: Optional pre-loaded conversation data
        max_workers: Maximum number of parallel workers
        
    Returns:
        Results from personality testing
    """
    logger.info(f"Loading W3 data and testing room {room_id} in parallel")
    
    # Use preloaded data if provided, otherwise load from CSV
    if preloaded_data is not None:
        logger.info("Using preloaded conversation data")
        conversations = preloaded_data
    else:
        # Load W3 data
        conversations = load_w3_data_from_csv(csv_path)
    
    if room_id not in conversations:
        logger.error(f"Room {room_id} not found in conversations")
        return {}
    
    # Get the conversation
    w3_messages = conversations[room_id]
    logger.info(f"Found conversation {room_id} with {len(w3_messages)} messages")
    
    # Convert to simulation format
    simulation_messages = convert_w3_to_simulation_format(w3_messages)
    
    # Generate personality combinations
    personality_combinations = generate_single_high_personality_combinations()
    personality_generator = PersonalityGenerator()
    
    # Create a function to run a single personality test
    def run_single_personality_test(personality: Dict[str, str]) -> Tuple[str, Dict]:
        """Run a single personality test and return results"""
        # Get the high trait name for labeling
        high_trait = [trait for trait, level in personality.items() if level == "high"][0]
        personality_name = f"high_{high_trait}"
        
        logger.info(f"=== Starting parallel test for personality: {personality_name} ===")
        logger.info(f"Personality: {personality}")
        
        try:
            # Create conversation-specific config
            personality_config = SimulationConfig(
                openai_api_key=config.openai_api_key,
                chatgpt_model=config.chatgpt_model,
                simulation_db_name=config.simulation_db_name,
                cache_dir=config.cache_dir,
                output_dir=config.output_dir,
                task=config.task,
                personality=None,  # We'll set this manually
                conversation_id=f"personality_test_{personality_name}",
                action_manager_prompt=config.action_manager_prompt
            )
            
            # Create a custom personality object with the zero-shot prompt
            zero_shot_prompt = personality_generator.generate_zero_shot_prompt(personality)
            custom_personality = Personality(
                name=personality_name,
                traits=personality,
                description=zero_shot_prompt
            )
            
            # Update the config with the custom personality
            personality_config.personality = custom_personality
            
            # Create pipeline for this personality
            pipeline = SimulationPipeline(personality_config)
            
            # Run simulation
            augmented_conversation = pipeline.simulate_conversation(
                conversation=simulation_messages,
                ai_insertion_points=ai_insertion_points
            )
            
            # Get statistics
            stats = pipeline.get_simulation_stats()
            
            # Store results
            result = {
                'personality': personality,
                'stats': stats,
                'pipeline': pipeline,
                'augmented_conversation': augmented_conversation
            }
            
            logger.info(f"=== Completed parallel test for personality: {personality_name} ===")
            logger.info(f"AI responses: {stats.get('ai_responses', 0)}")
            
            return personality_name, result
            
        except Exception as e:
            logger.error(f"Error testing personality {personality_name}: {str(e)}")
            return personality_name, {'error': str(e)}
    
    # Run personality tests in parallel
    results = {}
    logger.info(f"Starting parallel execution with {max_workers} workers")
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        # Submit all personality tests
        future_to_personality = {
            executor.submit(run_single_personality_test, personality): personality 
            for personality in personality_combinations
        }
        
        # Collect results as they complete
        for future in as_completed(future_to_personality):
            personality = future_to_personality[future]
            try:
                personality_name, result = future.result()
                results[personality_name] = result
                logger.info(f"Completed: {personality_name}")
            except Exception as e:
                high_trait = [trait for trait, level in personality.items() if level == "high"][0]
                personality_name = f"high_{high_trait}"
                logger.error(f"Exception in parallel execution for {personality_name}: {str(e)}")
                results[personality_name] = {'error': str(e)}
    
    # Save results
    save_personality_test_results(results, output_dir, f"room_{room_id}")
    
    logger.info(f"Parallel personality testing completed for room {room_id}")
    return results
