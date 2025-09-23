"""
Simulation Memory Manager

A memory manager for simulation that stores conversation history and generates
long-term memories with personality-aware processing.
"""

import time
import logging
import json
from typing import Dict, List, Optional
from dataclasses import dataclass
from collections import deque

logger = logging.getLogger(__name__)

@dataclass
class LongTermMemory:
    """Long-term memory structure for simulation"""
    summary: str
    insights: List[str]
    key_points: List[str]
    participants: List[str]
    timestamp: float
    personality_context: str
    personal_reflection: str  # AI's personal experience and perspective  # Which personality generated this memory

@dataclass
class SimulationConfig:
    """Configuration for simulation pipeline"""
    openai_api_key: str
    chatgpt_model: str = "gpt-4o-mini"
    simulation_db_name: str = "simulation.db"
    cache_dir: str = "simulation/cache"
    output_dir: str = "simulation/output"
    task: str = None
    personality: Optional[object] = None
    base_prompt: Optional[str] = None  # Custom base prompt for response generation
    action_manager_prompt: Optional[str] = None  # Custom prompt for action manager
    disable_cache: bool = True  # Disable LLM cache for simulations
    conversation_id: str = "default"  # Optional conversation identifier for parallel runs

class SimulationMemoryManager:
    """Memory manager for simulation with long-term memory generation"""
    
    def __init__(self, config: SimulationConfig, conversation_id: str = "default", personality=None):
        self.config = config
        self.conversation_id = conversation_id
        self.personality = personality
        self.messages = deque(maxlen=20)  # Rolling window of 20 most recent messages
        self.memory_queue = deque(maxlen=10)  # Keep last 10 long-term memories
        self.flush_threshold = 15  # Generate memory after 15 messages
        self.last_memory_ts = 0
        self.total_messages_processed = 0  # Track total messages to trigger memory generation
    
    def add_message(self, message, user_profile: Dict[str, str]):
        """Add a message to the conversation history and check for memory generation"""
        # Add message to conversation
        self.messages.append({
            'message': message,
            'user_profile': user_profile,
            'timestamp': time.time()
        })
        
        # Track total messages processed
        self.total_messages_processed += 1
        
        # Reduced logging - only log memory generation, not every message
        
        # Check if we should generate long-term memory
        # Generate memory every flush_threshold messages, but only if we have enough messages in the rolling window
        if (self.total_messages_processed % self.flush_threshold == 0 and 
            len(self.messages) >= self.flush_threshold):
            self._generate_long_term_memory()
    
    def get_context(self) -> Dict:
        """Get conversation context for decision making with long-term memory"""
        # Build context similar to web pipeline
        context = {'messages': []}
        
        # Messages are automatically limited to 20 by the deque maxlen
        for entry in self.messages:
            message = entry['message']
            user_profile = entry['user_profile']
            
            context['messages'].append({
                'role': message.role,
                'content': message.content,
                'user_id': message.user_id,
                'name': user_profile.get('name', 'Unknown'),
                'timestamp': message.ts
            })
        
        # Add latest long-term memory if available
        latest_memory = None
        if self.memory_queue:
            latest_memory = self.memory_queue[-1]
            context['latest_memory'] = latest_memory
        
        # Reduced logging - removed debug context logs
        return context
    
    def _generate_long_term_memory(self):
        """Generate long-term memory from recent conversation chunk"""
        try:
            # Get messages for memory generation (last flush_threshold messages)
            # Convert deque to list for slicing
            messages_list = list(self.messages)
            memory_messages = messages_list[-self.flush_threshold:] if len(messages_list) >= self.flush_threshold else messages_list
            if not memory_messages:
                return
            
            # Get previous memory for context
            previous_memory = self.memory_queue[-1] if self.memory_queue else None
            
            # Generate personality-aware memory
            memory_text = self._generate_personality_aware_memory(memory_messages, previous_memory)
            if not memory_text:
                return
            
            # Create new memory
            new_memory = LongTermMemory(
                summary=memory_text.get('summary', ''),
                insights=memory_text.get('insights', []),
                key_points=memory_text.get('key_points', []),
                participants=list(set(msg['user_profile'].get('name', 'Unknown') for msg in memory_messages)),
                timestamp=time.time(),
                personality_context=self._get_personality_description(),
                personal_reflection=memory_text.get('personal_reflection', '')
            )
            
            # Add to memory queue
            self.memory_queue.append(new_memory)
            self.last_memory_ts = new_memory.timestamp
            
            logger.info(f"Generated long-term memory for {self.conversation_id} with personality {self._get_personality_description()}")
            
        except Exception as e:
            logger.error(f"Error generating long-term memory: {str(e)}")
    
    def generate_final_memory(self):
        """Generate a final memory from any remaining messages at the end of conversation"""
        if len(self.messages) > 0:
            logger.info(f"Generating final memory from {len(self.messages)} remaining messages")
            self._generate_long_term_memory()
    
    def _generate_personality_aware_memory(self, messages: List[Dict], previous_memory: Optional[LongTermMemory] = None) -> Optional[Dict]:
        """Generate memory text with personality-specific processing"""
        try:
            # Convert messages to readable format
            conversation_text = "\n".join([
                f"{msg['user_profile'].get('name', 'Unknown')}: {msg['message'].content}" 
                for msg in messages
            ])
            
            # Get personality-specific system prompt
            personality_prompt = self._get_personality_memory_prompt()
            
            # Build system prompt with personality context
            system_prompt = f"""You are an AI with this personality analyzing a conversation segment:
{personality_prompt}

Create a structured summary of this conversation segment from your personality's perspective. Focus on what you would naturally find important or memorable.

Previous memory context:
{self._format_previous_memory(previous_memory) if previous_memory else "This is the first memory segment."}

Respond with EXACTLY this JSON format:
{{
    "summary": "Brief overview from your personality's perspective",
    "insights": ["Key insight 1", "Key insight 2", ...],
    "key_points": ["Important point 1", "Important point 2", ...],
    "personal_reflection": "Your personal experience and perspective on this conversation segment - how you felt, what stood out to you, your thoughts on the interaction"
}}"""
            
            # Generate memory using OpenAI (we'll need to import the client)
            from openai import OpenAI
            client = OpenAI(api_key=self.config.openai_api_key)
            
            response = client.chat.completions.create(
                model=self.config.chatgpt_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": f"Here is the conversation segment:\n{conversation_text}"}
                ],
                temperature=0.7,
                max_tokens=500
            )
            
            if not response.choices:
                logger.error("No response from OpenAI for memory generation")
                return None
            
            memory_text = response.choices[0].message.content.strip()
            
            # Parse JSON response
            try:
                memory_dict = json.loads(memory_text)
                return memory_dict
            except json.JSONDecodeError as e:
                logger.error(f"Failed to parse memory response as JSON: {e}")
                logger.error(f"Raw response: {memory_text}")
                return None
            
        except Exception as e:
            logger.error(f"Error generating personality-aware memory: {str(e)}")
            return None
    
    def _get_personality_description(self) -> str:
        """Get personality description for memory context"""
        if not self.personality:
            return "default"
        
        if hasattr(self.personality, 'name'):
            return self.personality.name
        elif hasattr(self.personality, 'traits'):
            return str(self.personality.traits)
        else:
            return str(self.personality)
    
    def _get_personality_memory_prompt(self) -> str:
        """Get personality-specific prompt for memory generation using the same zero-shot prompt"""
        if not self.personality:
            return "Default personality - balanced and neutral perspective."
        
        # Use the same PersonalityGenerator as the rest of the system
        try:
            from persona_test.src.app.services.personality_generator import PersonalityGenerator
            personality_generator = PersonalityGenerator()
            personality_dict = self.personality.traits if hasattr(self.personality, 'traits') else {}
            
            # Generate the same zero-shot prompt used elsewhere
            full_prompt = personality_generator.generate_zero_shot_prompt(personality_dict)
            
            # Extract just the personality part (same logic as response generator)
            if "You have the following personality:" in full_prompt:
                personality_prompt = "You have the following personality:" + full_prompt.split("You have the following personality:")[1]
            else:
                personality_prompt = full_prompt
            
            return personality_prompt
            
        except Exception as e:
            logger.warning(f"Could not generate personality prompt for memory: {str(e)}")
            return f"Personality: {self._get_personality_description()}. Focus on balanced perspective with attention to both task and social aspects."
    
    def _format_previous_memory(self, memory: LongTermMemory) -> str:
        """Format previous memory for context"""
        if not memory:
            return ""
        
        return f"""Previous Summary: {memory.summary}
Previous Insights: {', '.join(memory.insights)}
Previous Key Points: {', '.join(memory.key_points)}
Previous Personality Context: {memory.personality_context}"""
    
    def get_long_term_memories(self) -> List[LongTermMemory]:
        """Get all generated long-term memories"""
        return list(self.memory_queue)
    
    def save_long_term_memories(self, output_path: str) -> None:
        """Save long-term memories to a JSON file"""
        try:
            memories_data = []
            for memory in self.memory_queue:
                memories_data.append({
                    'summary': memory.summary,
                    'insights': memory.insights,
                    'key_points': memory.key_points,
                    'participants': memory.participants,
                    'timestamp': memory.timestamp,
                    'personality_context': memory.personality_context,
                    'personal_reflection': memory.personal_reflection
                })
            
            with open(output_path, 'w', encoding='utf-8') as f:
                json.dump(memories_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Saved {len(memories_data)} long-term memories to {output_path}")
            
        except Exception as e:
            logger.error(f"Error saving long-term memories: {str(e)}")
    
    def save_all_queues(self, cleanup: bool = False):
        """Save conversation data and generate final memory"""
        logger.info("Saving simulation conversation data")
        
        # Generate final memory if we have enough messages
        if len(self.messages) > 0:
            self._generate_long_term_memory()
        
        # In simulation, we don't need to persist to database
        # This method exists for compatibility with web pipeline
