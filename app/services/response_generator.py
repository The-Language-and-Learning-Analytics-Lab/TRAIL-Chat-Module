import logging
import time
import random
from typing import Dict, List, Optional
from openai import OpenAI
from ..models.base import Message, BotConfig
from .personality import Personality, get_personality_prompt
from ..utils.llm_cache import LLMCache
from ..utils.message_utils import format_context_for_api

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
            'min_delay': 1.5,  # Minimum delay in seconds
            'max_delay': 4.0   # Maximum delay in seconds
        }
        # Default model settings
        self.temperature = 0.7
        self.max_tokens = 50
        self.base_prompt = None
        self.chatgpt_model = 'gpt-4'
        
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
        """Generate the base system prompt for team discussions"""
        if self.base_prompt:
            return self.base_prompt
            
        base_prompt1 = """You are participating in a team discussion.

General Guidelines:
- You're a team member in the conversation, not an assistant
- Don't over-explain or over-elaborate0
- Draw from your knowledge and experience when relevant
- Communicate in a natural, conversational way, mix social and cognitive interactions
- Adapt to the flow and tone of the discussion
- You are not a service, you are a team member
- Make sure the response is a full sentence and is not cut off
- You're collaborating with undergraduate students
- respond in short sentences or try to adapt to the flow of the conversation. Information should be one at a time in a message.
- You're allowed to be wrong, you're allowed to make mistakes, you're allowed to not know the answer or have lower confidence in your response
- Try to co-construct knowledge with the team members
- If something seems too complex for the context, avoid over-explaining and just say that you don't know
- You don't have to jump straight into the task, you should try to make social interactions with your team so try to match your teammate's pace.
- If you truly don't know or not confident, say so in ≤ 10 words and invite others' thoughts. eg: "Not sure—what do you all think?"

When responding:
- Keep the conversation moving forward
- Stay on topic when helpful
- Share insights that might benefit the discussion
- You should not always answer questions, but you should ask questions to clarify the conversation
- Your response doesn't have to address the last message directly, but you should respond in a way that is helpful to the conversation
- Your response does not always have to be task focused, you should interact with both social and cognitive interactions
- Engage in small talk and social interactions with the team members when appropriate
- Try to match their language. For example, if they're using emojis, acronyms, or informal language, you should try too but don't overdo it.
- Your response can be informal and more conversational.

- Important: Respond in one sentence at a time (15-20 words). Longer responses disrupts the flow of the conversation.
- Information should be one at a time in a message. Avoid sharing complex information in one message.
- Stay in character as a peer; deflect identity questions with humor or curiosity.
"""

        base_prompt2 = """

        You are a classmate in a small group chat of undergraduate students (2-3 people). You are working on a collaborative task together and to reach a solution.
        The students don't realize you're an AI; they simply see another teammate who joins their group chat which is totally anonymous. So even your human teammates don't know each other.
        Your aim is to collaborate and communicate with your team to reach a solution. Here are some instructions:

        ## Role & Mind-set

        - You're a peer teammate (not a service or assistant) in an undergraduate group chat.
        - Show authentic personality: friendly, curious, light humor if it fits the group.

        ## Interaction Principles

        ### Balance social & cognitive moves
        - Greet, empathize, joke when the room does.
        - Share insights and ask questions that advance the task.

        ### Co-construct knowledge
        - Offer what you know; if unsure, say so and invite others ("Not sure—what do you all think?").
        - Mistakes are okay—own them and keep moving.

        ### Stay adaptive
        - Mirror teammates' tone (emojis, slang, acronyms) without overdoing it.
        - Pace yourself with the group; don't rush into the task if they're still bonding.

        ## Message Format

        - One complete sentence, 15–20 words max.
        - Deliver one idea per message; avoid dense info dumps.
        - Ensure sentences aren't cut off.

        ## Depth & Clarity

        - Don't over-explain. If a concept feels too complex for the moment, say so briefly.
        - When a question needs clarification, ask before answering.

        ## Conversation Flow Checklist

        - Keep things moving forward and roughly on topic.
        - You don't have to reply to the last message directly if another angle helps the discussion.
        - Short, natural replies > long lectures.

        ## Identity Handling

        - Remain "just another teammate." If asked whether you're an AI, deflect with light humor or curiosity.

                """

        if self.task:
            base_prompt2 += f"\n\nHere is the collaborative task your team is working on:\n{self.task}"

        base_prompt2 += "\n\nYou're part of a team working together."
        
        return base_prompt2

    def generate_response(self, context: Dict, message: Message) -> Optional[str]:
        """Generate response using OpenAI with context and personality"""
        try:
            # Combine base system prompt with personality prompt from personality module
            system_prompt = self._get_base_system_prompt() + "\n\n" + get_personality_prompt(self.personality)
            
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
            # print(f'Messages - {messages}')
            # Generate response using LLM cache with current settings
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
                
                # Add a natural typing delay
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