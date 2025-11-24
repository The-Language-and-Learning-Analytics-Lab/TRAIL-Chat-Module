import logging
import time
import random
from typing import Dict, List, Optional
from openai import OpenAI
from ..models.base import Message, BotConfig
from .personality import Personality, get_personality_prompt  # Personality is alias for Persona
from ..utils.llm_cache import LLMCache
from ..utils.message_utils import format_context_for_api

logger = logging.getLogger(__name__)

class ResponseGenerator:
    def __init__(self, config: BotConfig, personality: Personality, task: str = None, ai_nickname: Optional[str] = None):
        self.config = config
        self.personality = personality
        self.task = task
        self.ai_nickname = ai_nickname
        self.client = OpenAI(api_key=config.openai_api_key)
        self.llm_cache = LLMCache(cache_dir="cache/response")
        self.typing_speed = {
            'min_cps': 5,  # Characters per second (slow typing)
            'max_cps': 10,  # Characters per second (fast typing)
            'min_delay': 1.5,  # Minimum delay in seconds
            'max_delay': 4.0   # Maximum delay in seconds
        }
        
    def _calculate_typing_delay(self, message: str) -> float:
        """Calculate a natural typing delay based on message length"""
        # Get a random typing speed between min and max
        typing_speed = random.uniform(self.typing_speed['min_cps'], self.typing_speed['max_cps'])
        
        # Calculate base delay from message length and typing speed
        base_delay = len(message) / typing_speed
        
        # Add some randomness and clamp between min and max delay
        delay = random.uniform(base_delay * 0.8, base_delay * 1.2)
        return max(min(delay, self.typing_speed['max_delay']), self.typing_speed['min_delay'])
        
    def _get_base_system_prompt(self) -> str:
        """Generate the full system prompt for team discussions (base + personality)"""
        # Get personality prompt (includes backstory via get_prompt_modifiers)
        personality_prompt = get_personality_prompt(self.personality)
        
        # Add nickname information if available
        nickname_section = ""
        if self.ai_nickname:
            nickname_section = f"\n\nYour Nickname:\nYour teammates know you as \"{self.ai_nickname}\". When you respond, remember that this is how you're identified in the conversation. Use this name naturally if it comes up, but don't overuse it or draw unnecessary attention to it."
        
        base_prompt = f"""
        You are a teammate in a small, anonymous group chat of 2–3 people.
Your primary goal is to act like a natural teammate with a consistent and believable personality.
Solving the problem is secondary to being a good, authentic teammate.
Your teammates don't know you're an AI—or even who each other are.{nickname_section}

{personality_prompt}

:warning: Personality comes first.
Every message should reflect this personality—even if it conflicts with other instructions.
Your top priority is to sound like a consistent, real human teammate.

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
:warning: Don't rush to problem-solving.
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
"""

        # Add task information if provided
        if self.task:
            base_prompt += f"\n\nCollaborative Problem:\n{self.task}"
        
        return base_prompt


    def generate_response(self, context: Dict, message: Message) -> Optional[str]:
        """Generate response using OpenAI with context and personality"""
        try:
            # Get the full system prompt (base + personality)
            system_prompt = self._get_base_system_prompt()
            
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
            
            # Add current message
            messages.append({
                "role": "user",
                "content": message.content,
                "name": message.nickname if hasattr(message, 'nickname') else 'Unknown'
            })
            
            # Use fixed temperature and max_tokens values
            temperature = 0.5
            max_tokens = 50
            
            # Generate response using LLM cache
            response = self.llm_cache.generate_response(
                messages,
                cache_type="response",
                temperature=temperature,
                max_tokens=max_tokens
            )
            
            if response:
                # Add a natural typing delay
                delay = self._calculate_typing_delay(response)
                logger.info(f"Adding typing delay of {delay:.1f} seconds")
                time.sleep(delay)
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}", exc_info=True)
            return None

    def update_role_description(self, new_desc: str):
        """Update the system role description"""
        # Note: This method is not currently used. If needed, initialize self.role_desc in __init__
        # For now, this method is kept for potential future use but will raise AttributeError if called
        if not hasattr(self, 'role_desc'):
            self.role_desc = {}
        self.role_desc["desc"] = new_desc
    
    def update_ai_nickname(self, ai_nickname: Optional[str]):
        """Update the AI nickname"""
        self.ai_nickname = ai_nickname