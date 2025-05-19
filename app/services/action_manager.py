from typing import Dict, List, Optional
import logging
from ..models.models import Message, BotConfig
from ..models.personality_models import Personality
from ..utils.llm_cache import LLMCache
import time

logger = logging.getLogger(__name__)

class ActionManager:
    def __init__(self, config: BotConfig, personality: Optional[Personality] = None):
        self.config = config
        self.llm_cache = LLMCache(cache_dir="cache/decisions")
        self.personality = personality
        self.last_response_time = 0  # Track when we last responded
        self.min_time_between_responses = 30  # Minimum seconds between responses
        
    def should_respond(self, context: List[Dict], message: Message) -> bool:
        """Use LLM to decide whether to respond based on context and personality"""
        try:
            # Check if enough time has passed since last response
            current_time = time.time()
            time_since_last_response = current_time - self.last_response_time
            
            if time_since_last_response < self.min_time_between_responses:
                logger.info(f"Not enough time has passed since last response ({time_since_last_response:.1f}s < {self.min_time_between_responses}s)")
                return False
            
            # Check if message directly mentions or asks the AI
            is_direct_mention = False
            if context and len(context) > 0:
                last_message = context[-1]
                if last_message.get("role") == "user":
                    # Get AI's name from context
                    ai_name = None
                    for msg in context:
                        if msg.get("role") == "assistant" and msg.get("name"):
                            ai_name = msg.get("name")
                            break
                    
                    # Check if message mentions AI by name or contains a question
                    if ai_name and ai_name.lower() in last_message.get("content", "").lower():
                        is_direct_mention = True
                    elif "?" in last_message.get("content", ""):
                        is_direct_mention = True
            
            conversation = self._format_conversation(context)
            
            # Add personality-specific prompt modifiers
            personality_prompt = ""
            if self.personality:
                personality_prompt = self.personality.get_prompt_modifiers() + "\n\n"
            
            messages = [
                {"role": "system", "content": personality_prompt + self.ACTION_PROMPT},
                {"role": "user", "content": f"Current conversation:\n{conversation}\n\nLatest message: {message.content}\nIs this a direct mention or question to AI: {is_direct_mention}"}
            ]
            
            decision = self.llm_cache.generate_response(messages).strip().lower()
            should_respond = decision.startswith('respond:')
            
            if should_respond:
                reason = decision[8:].strip()  # Extract reason after "respond:"
                logger.info(f"Decided to respond because: {reason}")
                self.last_response_time = current_time  # Update last response time
            else:
                reason = decision[12:].strip()  # Extract reason after "don't respond:"
                logger.info(f"Decided not to respond because: {reason}")
            
            return should_respond
            
        except Exception as e:
            logger.error(f"Error in should_respond: {str(e)}", exc_info=True)
            return False  # Default to not responding if there's an error
    
    def _format_conversation(self, context: List[Dict]) -> str:
        """Format conversation context for the prompt"""
        formatted = []
        for msg in context:
            if msg["role"] == "system":
                formatted.append(f"Context: {msg['content']}")
            else:
                name = msg.get("name", "AI Teammate" if msg["role"] == "assistant" else "User")
                formatted.append(f"{name}: {msg['content']}")
        return "\n".join(formatted)

    ACTION_PROMPT = """You are the decision-making system for an AI teammate participating in a team conversation. Your role is to help the AI engage naturally in discussions while being highly selective about when to contribute.

Consider these factors when deciding whether to contribute:
1. Necessity of response
   - Is your input absolutely necessary at this point?
   - Would the conversation progress fine without your input?
   - Is someone explicitly requesting your input?
   
2. Team dynamics
   - Are teammates actively engaging with each other?
   - Is this a personal conversation between teammates?
   - Would your contribution interrupt a productive discussion?

3. Value of input
   - Do you have unique insights that would significantly advance the discussion?
   - Is your perspective critical for the team's progress?
   - Would your input help resolve confusion or clarify important points?

4. Discussion rhythm
   - Has there been sufficient pause in the conversation?
   - Have multiple messages passed since your last contribution?
   - Are teammates still processing the previous points?

Respond with either:
"Respond: [reason]" if joining the discussion is absolutely necessary, or
"Don't respond: [reason]" if there's any doubt about the need to contribute.

Examples:
- If someone asks you directly → "Respond: Direct question requires my input"
- If team is brainstorming productively → "Don't respond: Team is generating ideas effectively"
- If clarification needed → "Respond: Can provide critical clarification on technical point"
- If casual discussion → "Don't respond: Natural conversation between teammates"
- If rhetorical → "Don't respond: Comment wasn't meant to start discussion"

Remember:
- Only respond when absolutely necessary
- Let teammates drive the conversation
- Prioritize listening over speaking
- Wait for explicit invitations to contribute
- If in doubt, don't respond
- Let conversations flow naturally between teammates
- Respond to direct questions or when specifically mentioned
- Stay silent during personal conversations
- If the message seems incomplete, wait for the user to finish
"""  