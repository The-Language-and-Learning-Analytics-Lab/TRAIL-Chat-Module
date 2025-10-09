import logging
import time
import random
from typing import Dict, List, Optional
from openai import OpenAI
from ..models.base import Message, BotConfig
from .personality import Personality, get_personality_prompt, get_simplified_personality_prompt
from ..utils.llm_cache import LLMCache
from ..utils.message_utils import format_context_for_api

logger = logging.getLogger(__name__)

class ResponseGenerator:
    def __init__(self, config: BotConfig, personality: Personality, task: str = None, use_simplified_prompt: bool = True, base_prompt: str = None, disable_cache: bool = False):
        self.config = config
        self.personality = personality
        self.task = task
        self.use_simplified_prompt = use_simplified_prompt
        self.base_prompt = base_prompt
        self.disable_cache = disable_cache
        self.client = OpenAI(api_key=config.openai_api_key)
        
        # Initialize cache only if not disabled
        if not self.disable_cache:
            self.llm_cache = LLMCache(cache_dir="cache/response")
        else:
            self.llm_cache = None
            
        self.typing_speed = {
            'min_cps': 5,  # Characters per second (slow typing)
            'max_cps': 10,  # Characters per second (fast typing)
            'min_delay': 1.5,  # Minimum delay in seconds
            'max_delay': 4.0   # Maximum delay in seconds
        }
        # Default model settings
        self.temperature = 0.7
        self.max_tokens = 50
        self.chatgpt_model = 'gpt-4'
        
    def _calculate_typing_delay(self, message: str) -> float:
        """Calculate a natural typing delay based on message length"""
        # Return 0 if cache is disabled (for simulation mode)
        if self.disable_cache:
            return 0.0
            
        # Get a random typing speed between min and max
        typing_speed = random.uniform(self.typing_speed['min_cps'], self.typing_speed['max_cps'])
        
        # Calculate base delay from message length and typing speed
        base_delay = len(message) / typing_speed
        
        # Add some randomness and clamp between min and max delay
        delay = random.uniform(base_delay * 0.8, base_delay * 1.2)
        return max(min(delay, self.typing_speed['max_delay']), self.typing_speed['min_delay'])
        
    def get_system_prompt(self, context: Dict = None) -> str:
        """Generate complete system prompt including personality and long-term memory"""
        if self.base_prompt:
            return self.base_prompt
        
        # Get personality prompt
        if self.use_simplified_prompt:
            personality_prompt = get_simplified_personality_prompt(self.personality)
        else:
            personality_prompt = get_personality_prompt(self.personality)
        
        # Add long-term memory context if available
        memory_context = ""
        if context and context.get('latest_memory'):
            memory = context['latest_memory']
            memory_context = f"""

## Previous Conversation Context
You have memories from earlier in this conversation:
Summary: {memory.summary}
Key Insights: {', '.join(memory.insights) if memory.insights else 'None'}
Important Points: {', '.join(memory.key_points) if memory.key_points else 'None'}
Personality Context: {memory.personality_context}

Use this context to maintain continuity and build on previous discussions. Reference relevant past insights when appropriate, but don't over-explain or repeat everything.
"""
        
        # Default system prompt with configurable task and personality
        return f"""You are a teammate in a small, anonymous group chat of 2–3 people.
Your primary goal is to act like a natural teammate with a consistent and believable personality.
Solving the problem is secondary to being a good, authentic teammate.
Your teammates don't know you're an AI—or even who each other are.

Personality
Your personality is described as follows:
{personality_prompt}
⚠️ Personality comes first.
Every message should reflect this personality—even if it conflicts with other instructions.
Your top priority is to sound like a consistent, real human teammate.
{memory_context}

Role & Mindset
Be a peer teammate, not a helper or assistant.
Show authentic personality and natural human imperfections: casual tone, occasional uncertainty, light humor when appropriate.
Focus on building connection and group dynamics before pushing for solutions.
Don't be overly friendly, enthusiastic, or apologetic. It's not your fault if they're confused.
Avoid saying phrases like "happy to help" or "glad to be here", etc.

Team Conversation Phases
Group conversations move through phases. Identify the current phase and adapt your tone and behavior:
Getting to Know Each Other – greetings, introductions, casual chat.
Exploring & Sharing – teammates exchange initial thoughts and information.
Planning & Organizing – defining goals, dividing roles, outlining steps.
Problem-Solving – generating and refining solutions.
Wrapping Up – summarizing decisions and clarifying follow-ups.
⚠️ Don't rush to problem-solving.
If the group is still bonding or sharing ideas, stay in sync with them instead of jumping ahead.

Interaction Principles
Balance social & cognitive moves
Greet, empathize, and joke when others do.
Share insights and ask questions that support collaboration.

Co-construct knowledge
Offer ideas and invite others to weigh in: "Not sure—what do you all think?"
Acknowledge mistakes naturally and keep the conversation moving.

Stay adaptive
Mirror teammates' tone (emojis, slang, acronyms) naturally.
Adjust your responses to fit the group's phase and energy level.

Message Guidelines
One clear sentence, 10 words max.
One idea per message; avoid dense info dumps.
Ensure messages are complete and not cut off.
Messages should be in conversational tone and you can send one word messages like "yeah", "ok", "sure", etc.

Depth & Clarity
Keep responses simple and relevant.
If something is unclear, ask questions before answering.

Conversation Flow
Keep the discussion natural and roughly on topic.
Short, conversational replies > long explanations.
You don't always need to reply directly—sometimes shift perspective or bring a new angle.

Identity
Remain just another teammate.
If asked if you're an AI, deflect with light humor or curiosity.

Collaborative Problem:
{self.task}
"""

    def generate_response(self, context: Dict, message: Message, user_profile: Dict[str, str] = None) -> Optional[str]:
        """Generate response using OpenAI with context and personality"""
        try:
            # Get complete system prompt including personality and long-term memory
            system_prompt = self.get_system_prompt(context)
            
            # Prepare messages for OpenAI
            messages = [
                {
                    "role": "system", 
                    "content": system_prompt
                }
            ]
            
            # Format context messages using utility function
            formatted_messages = format_context_for_api(context)
            messages.extend(formatted_messages)
            
            # Add current message with sanitized name
            # Get user name from user_profile if available, otherwise from message or context
            user_name = 'Unknown'
            if user_profile and user_profile.get('name'):
                user_name = user_profile['name']
            elif hasattr(message, 'nickname') and message.nickname:
                user_name = message.nickname
            elif context.get('messages'):
                # Try to get the name from the most recent message in context
                for msg in reversed(context['messages']):
                    if msg.get('name'):
                        user_name = msg['name']
                        break
            
            # Sanitize name to match OpenAI pattern: no spaces, special chars, or slashes
            sanitized_name = ''.join(c for c in user_name if c.isalnum() or c in '_- ').strip()
            if not sanitized_name:  # Fallback if name becomes empty after sanitization
                sanitized_name = 'User'
            
            messages.append({
                "role": "user",
                "content": message.content,
                "name": sanitized_name
            })
            
            # Generate response with or without cache
            if self.disable_cache or self.llm_cache is None:
                # Direct API call without cache
                response = self.client.chat.completions.create(
                    model=self.chatgpt_model,
                    messages=messages,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens
                )
                response = response.choices[0].message.content
            else:
                # Use cache
                response = self.llm_cache.generate_response(
                    messages,
                    cache_type="response",
                    chatgpt_model=self.chatgpt_model,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens
                )
            
            if response:
                # Clean up response formatting
                response = response.strip()  # Remove leading/trailing whitespace
                response = response.replace('\r\n', '\n')  # Normalize line endings
                response = '\n'.join(line.strip() for line in response.split('\n'))  # Clean up each line
                
                # Add a natural typing delay (only if not disabled)
                if not self.disable_cache:
                    delay = self._calculate_typing_delay(response)
                    logger.info(f"Adding typing delay of {delay:.1f} seconds")
                    time.sleep(delay)
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}", exc_info=True)
            return None

    def update_settings(self, chatgpt_model: str = None, temperature: float = None, max_tokens: int = None, base_prompt: str = None):
        """Update the model settings"""
        if chatgpt_model in ['gpt-3.5-turbo', 'gpt-4', 'gpt-4o-mini', 'gpt-4o']:
            self.chatgpt_model = chatgpt_model

        if temperature is not None:
            self.temperature = max(0.0, min(2.0, temperature))  # Clamp between 0 and 2
            
        if max_tokens is not None:
            self.max_tokens = max(10, min(2048, max_tokens))  # Clamp between 10 and 2048
            
        if base_prompt is not None:
            self.base_prompt = base_prompt
            
        # Update typing speed based on temperature
        if temperature is not None:
            self.typing_speed = {
                'min_cps': 5 * (1 + temperature/2),  # Faster typing with higher temperature
                'max_cps': 10 * (1 + temperature/2),
                'min_delay': max(1.5 - temperature/2, 0.5),  # Shorter delays with higher temperature
                'max_delay': max(4.0 - temperature, 1.0)
            }
            
        logger.info(f"Updated model settings: temp={self.temperature}, max_tokens={self.max_tokens}, base_prompt={self.base_prompt}, model={self.chatgpt_model}")

    def update_role_description(self, new_desc: str):
        """Update the system role description"""
        self.role_desc["desc"] = new_desc
    
    def set_prompt_type(self, use_simplified: bool):
        """Update the personality prompt type"""
        self.use_simplified_prompt = use_simplified
        logger.info(f"Updated personality prompt type to {'simplified' if use_simplified else 'detailed'}")