from typing import Dict, List, Optional
import logging
import json
import re
from ..models.models import Message, BotConfig
from ..models.personality_models import Personality
from ..utils.llm_cache import LLMCache
from ..utils.message_utils import format_context_for_api
from .personality import get_personality_prompt

logger = logging.getLogger(__name__)

class ActionManager:
    def __init__(self, config: BotConfig, personality: Optional[Personality] = None):
        self.config = config
        self.llm_cache = LLMCache(cache_dir="cache/decisions")
        self.personality = personality  # Keep personality but don't use in prompt
        self.last_decision_reason = None  # Track decision reason
        
    def should_respond(self, context: Dict) -> bool:
        """Decide whether to respond based on conversation context
        
        Args:
            context (Dict): Context from memory manager containing all messages including the latest one
            
        Returns:
            bool: True if should respond, False otherwise
        """
        try:
            # Use separated system and user prompts
            messages = [
                {"role": "system", "content": self.get_system_prompt()},
                {"role": "user", "content": self.get_user_prompt(context)}
            ]
            
            decision = self.llm_cache.generate_response(messages).strip()
            
            # Extract JSON from response (handle cases where AI adds extra formatting)
            
            # Try to find JSON in the response
            json_match = re.search(r'\{[^}]*"should_respond"[^}]*\}', decision)
            if json_match:
                decision = json_match.group(0)
            
            decision_json = json.loads(decision)
            
            should_respond = bool(decision_json["should_respond"])
            reason = str(decision_json["reason"])
            
            # Store decision reason for tracking
            self.last_decision_reason = reason
            
            if should_respond:
                logger.info(f"Decided to respond because: {reason}")
            else:
                logger.info(f"Decided not to respond because: {reason}")
            
            return should_respond
                
        except (json.JSONDecodeError, ValueError, KeyError) as e:
            logger.error(f"Failed to parse JSON response: {e}. Raw response: {decision}")
            self.last_decision_reason = f"json_parse_error: {str(e)}"
            return False  # Default to not responding if JSON parsing fails
        except Exception as e:
            logger.error(f"Error in should_respond: {str(e)}", exc_info=True)
            self.last_decision_reason = f"general_error: {str(e)}"
            return False  # Default to not responding if there's an error

    def get_system_prompt(self) -> str:
        """Generate the system prompt with personality integration"""
        base_system_prompt = """You are the decision-making system for an AI teammate in a team conversation. 
Your role is to decide whether the AI should contribute naturally and appropriately, balancing engagement and listening.

## Your Role
You analyze conversation context and determine if the AI should respond based on:
1. **Potential Contribution** - Can your input add value or insight?
2. **Team Dynamics** - Is this an ongoing group discussion or private moment?
3. **Value of Input** - Does your perspective help move the conversation forward?
4. **Conversation Flow** - Is it a good, natural time to contribute?

## Response Format
You must respond with EXACTLY this JSON format and NOTHING ELSE:

{
  "should_respond": true/false,
  "reason": "brief reason (1-5 words)"
}

## CRITICAL RULES
- Output ONLY the JSON object (no markdown, no explanations, no extra text)
- Do NOT use **bold** or any formatting
- Do NOT add "Prompt", "Decision", or any other labels
- Start your response with { and end with }
- Use `true`/`false` (not strings)
- Keep `reason` short and clear
- Ensure proper JSON syntax"""
        
        # Add personality-specific guidance if available
        if self.personality:
            personality_guidance = f"""

## Personality Context
You are {self.personality.name}: {self.personality.description}

Consider your personality traits when making decisions:
- How would {self.personality.name} typically engage in team discussions?
- What would be natural for your personality type?
- Balance your inherent traits with appropriate team dynamics."""
            return base_system_prompt + personality_guidance
        
        return base_system_prompt

    def get_user_prompt(self, context: Dict) -> str:
        """Generate the user prompt with conversation context"""
        formatted_messages = format_context_for_api(context)
        
        # Build the conversation context for the user prompt
        conversation_context = "Here is the current conversation:\n\n"
        
        if not formatted_messages:
            conversation_context += "No conversation messages available.\n"
        else:
            for msg in formatted_messages:
                conversation_context += f"{msg.get('name', 'Unknown')}: {msg['content']}\n"
        
        conversation_context += "\nShould the AI respond to this conversation? Consider the decision factors and respond with JSON only."
        
        return conversation_context
