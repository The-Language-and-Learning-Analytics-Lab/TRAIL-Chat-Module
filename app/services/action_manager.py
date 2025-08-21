from typing import Dict, List, Optional
import logging
from ..models.models import Message, BotConfig
from ..models.personality_models import Personality
from ..utils.llm_cache import LLMCache
from ..utils.message_utils import format_context_for_api

logger = logging.getLogger(__name__)

class ActionManager:
    def __init__(self, config: BotConfig, personality: Optional[Personality] = None):
        self.config = config
        self.llm_cache = LLMCache(cache_dir="cache/decisions")
        self.personality = personality  # Keep personality but don't use in prompt
        
    def should_respond(self, context: Dict) -> bool:
        """Decide whether to respond based on conversation context
        
        Args:
            context (Dict): Context from memory manager containing all messages including the latest one
            
        Returns:
            bool: True if should respond, False otherwise
        """
        try:
            # Format all context messages using utility function
            formatted_messages = format_context_for_api(context)
            
            # Start with system message
            messages = [{"role": "system", "content": self.ACTION_PROMPT}]
            
            # Add each conversation message separately
            for msg in formatted_messages:
                messages.append({
                    "role": "user",
                    "content": f"{msg.get('name', 'Unknown')}: {msg['content']}"
                })
            
            decision = self.llm_cache.generate_response(messages).strip().lower()
            should_respond = decision.startswith('respond:')
            
            if should_respond:
                reason = decision[8:].strip()  # Extract reason after "respond:"
                logger.info(f"Decided to respond because: {reason}")
            else:
                reason = decision[12:].strip()  # Extract reason after "don't respond:"
                logger.info(f"Decided not to respond because: {reason}")
            
            return should_respond
                
        except Exception as e:
            logger.error(f"Error in should_respond: {str(e)}", exc_info=True)
            return False  # Default to not responding if there's an error

    ACTION_PROMPT = """You are the decision-making system for an AI teammate participating in a team conversation. Your role is to help the AI participate naturally in discussions while maintaining a good balance of engagement.

                    Consider these factors when deciding whether to contribute:
                    1. Potential for contribution
                    - Could your input add to the conversation?
                    - Might the conversation benefit from your perspective?
                    - Would others find your input interesting or helpful?
                    
                    2. Team dynamics
                    - Is there an ongoing discussion you could join?
                    - Is this a private moment between teammates?
                    - Could your contribution add to the discussion flow?

                    3. Value of input
                    - Do you have thoughts that could add to the discussion?
                    - Could your perspective offer something interesting?
                    - Would your input help move things forward?

                    4. Conversation flow
                    - Does it feel like a good time to contribute?
                    - Has there been some space since your last message?
                    - Would your input feel natural in the conversation?

                    Respond with either:
                    "Respond: [reason]" if you think contributing would be good, or
                    "Don't respond: [reason]" if it might be better to wait.

                    Examples:
                    - If someone asks something → "Respond: Can help answer this question"
                    - If there's a discussion → "Respond: Have a relevant point to add"
                    - If sharing ideas → "Respond: Can offer an interesting perspective"
                    - If very personal chat → "Don't respond: Private conversation moment"
                    - If unclear context → "Don't respond: Need more context to contribute meaningfully"

                    Remember:
                    - Join in when you have something to add
                    - Be part of the natural conversation flow
                    - Mix listening and contributing
                    - Look for good moments to participate
                    - It's okay to join discussions
                    - Keep the conversation flowing naturally
                    - Respect private moments
                    - If a message seems unfinished, wait a bit
                    """  