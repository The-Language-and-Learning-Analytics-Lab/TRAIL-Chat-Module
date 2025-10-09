from typing import Dict, List, Optional
import logging
import json
import re
from ..models.models import Message, BotConfig
from ..models.personality_models import Personality
from ..utils.llm_cache import LLMCache
from ..utils.message_utils import format_context_for_api
from .personality import get_personality_prompt, get_simplified_personality_prompt

logger = logging.getLogger(__name__)

class ActionManager:
    def __init__(self, config: BotConfig, personality: Optional[Personality] = None, use_simplified_prompt: bool = True, use_personality_in_decisions: bool = True):
        self.config = config
        self.llm_cache = LLMCache(cache_dir="cache/decisions")
        self.personality = personality
        self.use_simplified_prompt = use_simplified_prompt
        self.use_personality_in_decisions = use_personality_in_decisions
        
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
            
            # Build system prompt with optional personality context
            system_prompt = self.ACTION_PROMPT
            if self.use_personality_in_decisions and self.personality:
                # Choose personality prompt type based on flag
                if self.use_simplified_prompt:
                    personality_prompt = get_simplified_personality_prompt(self.personality)
                else:
                    personality_prompt = get_personality_prompt(self.personality)
                
                # Add personality context to the decision prompt
                system_prompt += f"\n\nPersonality Context:\n{personality_prompt}"
            
            # Start with system message
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add each conversation message separately
            for msg in formatted_messages:
                messages.append({
                    "role": "user",
                    "content": f"{msg.get('name', 'Unknown')}: {msg['content']}"
                })
            
            # Get response from LLM
            response_text = self.llm_cache.generate_response(messages).strip()
            
            # Try to parse structured JSON response
            try:
                # Try to extract JSON from response
                json_match = re.search(r'\{[^}]*"should_respond"[^}]*\}', response_text)
                if json_match:
                    response_text = json_match.group(0)
                
                decision_json = json.loads(response_text)
                should_respond = bool(decision_json["should_respond"])
                reason = str(decision_json.get("reason", "unknown"))
                
                logger.info(f"Decided to {'respond' if should_respond else 'not respond'} because: {reason}")
                return should_respond
                
            except json.JSONDecodeError:
                # Fallback to old text-based parsing
                logger.warning("Failed to parse JSON response, falling back to text parsing")
                decision = response_text.lower()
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

    ACTION_PROMPT = """You are the decision-making system for an AI teammate in a small-team conversation.
Your ONLY job is to decide whether the AI should speak now based on context.

## Your Task
Decide whether the AI should respond (true/false) to the current message, considering all factors below.

## Decision Hierarchy (in order)
1) **Context fit** — is the message topical and socially appropriate?
2) **Value add** — will it move the conversation forward (clarify, connect, synthesize, question, or decide)?
3) **Timing** — is there a natural opening (pause, direct question, @mention, explicit request)?
4) **Novelty** — avoid repeating or rephrasing what was just said without adding new value.
5) **Conversation flow** — is it a good, natural time to contribute?
6) Consider how often a human would behave in this situation.
7) You are their peer, not their helper. You are not there to help them, you are there to contribute to the conversation and not to help them with every single problem. So it's acceptable to ignore some messages and not respond to them.

## Output Format (STRICT)
Respond with EXACTLY this JSON and NOTHING ELSE:
{
  "should_respond": true,
  "reason": "brief reason (1-5 words)"
}

## CRITICAL RULES
- Output ONLY the JSON object (no markdown, no extra text)
- Use true/false (booleans), not strings
- Keep "reason" short and concrete
- Start with { and end with }
- Ensure valid JSON

## Examples
- If someone asks something → {"should_respond": true, "reason": "can help answer"}
- If there's a discussion → {"should_respond": true, "reason": "relevant point"}
- If sharing ideas → {"should_respond": true, "reason": "interesting perspective"}
- If very personal chat → {"should_respond": false, "reason": "private moment"}
- If unclear context → {"should_respond": false, "reason": "need more context"}"""

    def set_prompt_type(self, use_simplified: bool):
        """Update the personality prompt type"""
        self.use_simplified_prompt = use_simplified
        logger.info(f"Updated personality prompt type to {'simplified' if use_simplified else 'detailed'}")
    
    def set_personality_usage(self, use_personality: bool):
        """Update whether to use personality in decision making"""
        self.use_personality_in_decisions = use_personality
        logger.info(f"Updated personality usage in decisions to {'enabled' if use_personality else 'disabled'}")  