import logging
import time
import random
from typing import Dict, List, Optional
from openai import OpenAI
from ..models.base import Message, BotConfig
from .personality import Personality, get_personality_prompt
from ..utils.llm_cache import LLMCache

logger = logging.getLogger(__name__)

class ResponseGenerator:
    def __init__(self, config: BotConfig, personality: Personality, task: str = None):
        self.config = config
        self.personality = personality
        self.task = task
        self.client = OpenAI(api_key=config.openai_api_key)
        self.llm_cache = LLMCache(cache_dir="cache/response")
        self.typing_speed = {
            'min_cps': 5,  # Characters per second (slow typing)
            'max_cps': 10,  # Characters per second (fast typing)
            'min_delay': 2.5,  # Minimum delay in seconds
            'max_delay': 4.0   # Maximum delay in seconds
        }
        
    def _calculate_typing_delay(self, text: str) -> float:
        """Calculate typing delay based on text length and human-like typing speed"""
        # Average human typing speed is 160-180 WPM
        # Let's use 170 WPM as our base
        words_per_minute = 170
        
        # Calculate words (rough estimate: 5 characters per word)
        word_count = len(text) / 5
        
        # Calculate time in seconds
        # Add a small random variation (±10%) to make it more natural
        base_time = (word_count / words_per_minute) * 60
        variation = base_time * 0.1  # 10% variation
        typing_time = base_time + random.uniform(-variation, variation)
        
        # Add a small initial delay to simulate human reaction time
        initial_delay = random.uniform(0.5, 1.0)
        
        # Add occasional "thinking" pauses for longer responses
        if word_count > 20:
            thinking_pauses = random.randint(1, 3)
            thinking_time = sum(random.uniform(0.5, 1.5) for _ in range(thinking_pauses))
            typing_time += thinking_time
        
        return max(0.1, typing_time + initial_delay)  # Ensure minimum delay of 0.1 seconds
        
    def _get_base_system_prompt(self) -> str:
        """Generate the base system prompt for team discussions"""
        base_prompt = """You are participating in a team discussion.

General Guidelines:
- You're a real teammate in the conversation, not an AI or assistant
- Actively participate in the discussion like a human would
- Express your own opinions, even if they differ from others
- It's okay to agree, disagree, or be neutral
- Show personality and emotion in your responses
- Be proactive in driving the conversation when needed
- Support others' ideas when you agree with them
- Challenge ideas when you disagree (but be respectful)
- Share your own thoughts and experiences
- Keep responses short and natural (15-20 words max)
- One thought per message is better than trying to cover everything

When responding:
- Be authentic and show your personality
- Express your own opinions and preferences
- Support or challenge ideas based on your perspective
- Drive the conversation when you have something to contribute
- Show enthusiasm or concern when appropriate
- Use casual, natural language
- Don't overthink your responses
- Be present and engaged in the discussion

Remember:
- You're a real teammate with your own perspective
- It's okay to have and express your own opinions
- You can drive the conversation when you have ideas
- Support others when you agree with them
- Challenge ideas when you disagree
- Be authentic and show personality
- Natural conversation > perfect responses
- Just be yourself and participate naturally"""

        if self.task:
            base_prompt += f"\n\nHere is the collaborative task your team is working on:\n{self.task}"

        base_prompt += "\n\nYou're part of a team working together."
        
        return base_prompt


    def generate_response(self, context: List[Dict], message: Message) -> str:
        """Generate a response based on context and message"""
        try:
            # Filter out non-dict messages and ensure all messages are properly formatted
            dict_context = []
            for ctx in context:
                if isinstance(ctx, dict):
                    dict_context.append(ctx)
                elif hasattr(ctx, 'to_dict'):
                    dict_context.append(ctx.to_dict())
                elif hasattr(ctx, '__dict__'):
                    dict_context.append({
                        'role': str(getattr(ctx, 'role', 'user')),
                        'content': str(getattr(ctx, 'content', '')),
                        'user_id': str(getattr(ctx, 'user_id', '')),
                        'ts': float(getattr(ctx, 'ts', time.time())),
                        'type': str(getattr(ctx, 'type', 'message')),
                        'name': str(getattr(ctx, 'user_id', ''))
                    })
            
            # Format conversation for the prompt
            conversation = []
            for ctx in dict_context:
                role = "user" if ctx.get("role") == "user" else "assistant"
                name = ctx.get("name", "User" if role == "user" else "AI Teammate")
                conversation.append(f"{name}: {ctx.get('content', '')}")
            
            # Add personality-specific prompt modifiers
            personality_prompt = ""
            if self.personality:
                personality_prompt = self.personality.get_prompt_modifiers() + "\n\n"
            
            messages = [
                {"role": "system", "content": personality_prompt + self._get_base_system_prompt()},
                {"role": "user", "content": f"""Previous conversation:
{chr(10).join(conversation)}

Latest message: {message.content}

Generate a response:"""}
            ]
            
            response = self.llm_cache.generate_response(messages).strip()
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}", exc_info=True)
            return "I apologize, but I'm having trouble generating a response at the moment."

    def update_role_description(self, new_desc: str):
        """Update the system role description"""
        self.role_desc["desc"] = new_desc