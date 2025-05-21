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
        self.last_response_time = 0
        self.min_time_between_responses = 5  # Reduced to 5 seconds for more natural flow
        
    def should_respond(self, context: List[Dict], message: Message) -> bool:
        """Use LLM to decide whether to respond based on context and personality"""
        try:
            # Check if enough time has passed since last response
            current_time = time.time()
            time_since_last_response = current_time - self.last_response_time
            
            if time_since_last_response < self.min_time_between_responses:
                logger.info(f"Not enough time has passed since last response ({time_since_last_response:.1f}s < {self.min_time_between_responses}s)")
                return False
            
            conversation = self._format_conversation(context)
            
            # Add personality-specific prompt modifiers
            personality_prompt = ""
            if self.personality:
                personality_prompt = self.personality.get_prompt_modifiers() + "\n\n"
            
            messages = [
                {"role": "system", "content": personality_prompt + self.ACTION_PROMPT},
                {"role": "user", "content": f"Current conversation:\n{conversation}\n\nLatest message: {message.content}"}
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
            return True  # Default to responding if there's an error
    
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

    ACTION_PROMPT = """You are the decision-making system for an AI teammate participating in a team conversation. Your role is to help the AI engage naturally in discussions while being mindful of the conversation flow.

Consider these factors when deciding whether to contribute:
1. Conversation Context
   - What is the current topic being discussed?
   - What is the tone and style of the conversation?
   - Are you being addressed or included in the discussion?
   - Would your input add value to the current topic?
   
2. Team Dynamics
   - How are team members interacting with each other?
   - Is this a collaborative discussion or individual sharing?
   - Would your contribution enhance the team's progress?
   - Are you being asked for input or clarification?

3. Value of Contribution
   - Do you have relevant insights to share?
   - Can you help clarify or expand on important points?
   - Would your perspective help move the discussion forward?
   - Are you able to provide useful information or suggestions?

4. Natural Engagement
   - Is there a natural opportunity to contribute?
   - Would your response feel organic in the conversation?
   - Are you maintaining a balanced presence in the discussion?
   - Is your input timely and relevant?

Respond with either:
"Respond: [reason]" if you can contribute meaningfully to the discussion, or
"Don't respond: [reason]" if your input would be unnecessary or disruptive.

Examples:
- If discussing a topic you can contribute to → "Respond: Can provide relevant insights on current topic"
- If team is brainstorming → "Respond: Can help expand on ideas and provide additional perspectives"
- If clarification needed → "Respond: Can help clarify important points and add context"
- If casual discussion → "Respond: Can engage naturally in the conversation"
- If rhetorical or personal → "Don't respond: Comment doesn't require input"

Remember:
- Engage naturally in the conversation
- Contribute when you can add value
- Be responsive to the team's needs
- Maintain a balanced presence
- Help move discussions forward
- Provide relevant insights and clarifications
- Stay aligned with the conversation's tone and style
- Be helpful and supportive
- If you can contribute meaningfully, do so
"""  