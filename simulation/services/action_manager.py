"""
Simulation Action Manager

A wrapper around the main ActionManager that allows for custom prompts.
"""

import logging
from typing import Dict, Optional
from openai import OpenAI

logger = logging.getLogger(__name__)

class SimulationActionManager:
    """Action manager for simulation with configurable prompts"""
    
    def __init__(self, action_manager, custom_prompt: Optional[str] = None):
        self.action_manager = action_manager
        self.custom_prompt = custom_prompt
        self.client = None
        self.last_decision_reason = None  # Track decision reason
        self.last_confidence_score = None  # Track confidence score
        
        # Initialize OpenAI client if we have a custom prompt
        if self.custom_prompt and hasattr(action_manager, 'config'):
            self.client = OpenAI(api_key=action_manager.config.openai_api_key)
    
    def should_respond(self, context: Dict) -> bool:
        """Decide whether to respond, using custom prompt if provided"""
        import logging
        logger = logging.getLogger(__name__)
        
        # Reduced logging - only log decisions, not setup details
        if self.custom_prompt == "USE_COMPREHENSIVE_PROMPT" or (self.custom_prompt and self.client):
            return self._should_respond_with_custom_prompt(context)
        else:
            # Use original action manager and try to extract reason
            result = self.action_manager.should_respond(context)
            # Try to get reason from original action manager if available
            if hasattr(self.action_manager, 'last_decision_reason'):
                self.last_decision_reason = self.action_manager.last_decision_reason
            else:
                self.last_decision_reason = "fallback_decision"
            return result
    
    def _should_respond_with_custom_prompt(self, context: Dict) -> bool:
        """Use custom prompt to decide whether to respond"""
        import logging
        logger = logging.getLogger(__name__)
        
        # Reduced logging - removed verbose setup logs
        try:
            # Prepare the conversation context for the custom prompt
            conversation_text = self._format_context_for_prompt(context)
            
            # Get personality prompt if available
            personality_prompt = self._get_personality_prompt()
            
            # Create the comprehensive binary decision system prompt
            system_prompt = f"""You are the decision-making system for an AI teammate in a small-team conversation.
Your ONLY job is to decide whether the AI should speak now based on context and personality.

## Personality Context
{personality_prompt}

## Your Task
Decide whether the AI should respond (true/false) to the current message, considering all factors below.

## Decision Hierarchy (in order)
1) **Personality fit** — would this persona naturally chime in now? Some personalities are more likely to speak than others.
2) **Context fit** — is the message topical and socially appropriate?
3) **Value add** — will it move the conversation forward (clarify, connect, synthesize, question, or decide)?
4) **Timing** — is there a natural opening (pause, direct question, @mention, explicit request)?
5) **Novelty** — avoid repeating or rephrasing what was just said without adding new value.
6) **Conversation flow** — is it a good, natural time to contribute?
7) Consider how often a human would behave in this situation.
8) You are their peer, not their helper. You are not there to help them, you are there to contribute to the conversation and not to help them with every single problem. So it's acceptable to ignore some messages and not respond to them.

## Personality Influence
**Let the personality naturally influence your decision. Consider how this specific personality type would naturally behave in this situation, but don't let it override good judgment about when to speak or listen.**

## Output Format (STRICT)
Respond with EXACTLY this JSON and NOTHING ELSE:
{{
  "should_respond": true,
  "reason": "brief reason (1-5 words)"
}}

## CRITICAL RULES
- Output ONLY the JSON object (no markdown, no extra text)
- Use true/false (booleans), not strings
- Keep "reason" short and concrete
- Start with {{ and end with }}
- Ensure valid JSON"""

            # Create user prompt with conversation context
            user_prompt = f"""## Conversation Context
{conversation_text}

Based on the conversation above, should the AI respond to the current message?"""

            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ]
            
            # Make API call (reduced logging)
            response = self.client.chat.completions.create(
                model=self.action_manager.config.chatgpt_model,
                messages=messages,
                temperature=0.1,  # Low temperature for consistent decision-making
                max_tokens=50  # Increased to allow for JSON response
            )
            
            # Parse JSON response
            decision_text = response.choices[0].message.content.strip()
            
            # Try to extract JSON from response
            import json
            import re
            
            # Try to find JSON in the response
            json_match = re.search(r'\{[^}]*"should_respond"[^}]*\}', decision_text)
            if json_match:
                decision_text = json_match.group(0)
            
            try:
                decision_json = json.loads(decision_text)
                should_respond = bool(decision_json["should_respond"])
                reason = str(decision_json.get("reason", "unknown"))
                
                # Store decision reason for tracking
                self.last_decision_reason = reason
                
                return should_respond
                
            except json.JSONDecodeError as e:
                logger.error(f"JSON parsing failed: {e}")
                logger.error(f"Raw response: {decision_text}")
                raise
            
        except Exception as e:
            logger.error(f"Error in custom action manager: {str(e)}")
            # Fallback to original action manager
            self.last_decision_reason = f"error_fallback: {str(e)}"
            return self.action_manager.should_respond(context)
    
    def _get_personality_prompt(self) -> str:
        """Get personality prompt if available"""
        try:
            # Check if we have access to personality through the action manager
            if hasattr(self.action_manager, 'personality') and self.action_manager.personality:
                # Import PersonalityGenerator here to avoid circular imports
                from persona_test.src.app.services.personality_generator import PersonalityGenerator
                
                personality_generator = PersonalityGenerator()
                personality_dict = self.action_manager.personality.traits if hasattr(self.action_manager.personality, 'traits') else {}
                
                # Generate personality prompt
                full_prompt = personality_generator.generate_zero_shot_prompt(personality_dict)
                
                # Extract only the personality part (exclude the collaboration setting part)
                if "You have the following personality:" in full_prompt:
                    personality_prompt = "You have the following personality:" + full_prompt.split("You have the following personality:")[1]
                else:
                    personality_prompt = full_prompt
                
                return personality_prompt
            else:
                return "No specific personality defined - use neutral, collaborative teammate behavior."
        except Exception as e:
            logger.warning(f"Could not generate personality prompt: {str(e)}")
            return "No specific personality defined - use neutral, collaborative teammate behavior."
    
    def _format_context_for_prompt(self, context: Dict) -> str:
        """Format conversation context for the custom prompt including long-term memory"""
        context_parts = []
        
        # Add long-term memory if available
        if context.get('latest_memory'):
            memory = context['latest_memory']
            context_parts.append(f"=== PREVIOUS CONVERSATION SUMMARY ===")
            context_parts.append(f"Summary: {memory.summary}")
            if memory.insights:
                context_parts.append(f"Key Insights: {', '.join(memory.insights)}")
            if memory.key_points:
                context_parts.append(f"Important Points: {', '.join(memory.key_points)}")
            context_parts.append(f"Personality Context: {memory.personality_context}")
            context_parts.append("")
        
        # Add recent conversation
        if context.get('messages'):
            context_parts.append("=== RECENT CONVERSATION ===")
            formatted_messages = []
            for msg in context['messages']:
                role = msg.get('role', 'unknown')
                content = msg.get('content', '')
                name = msg.get('name', 'Unknown')
                
                if role == 'user':
                    formatted_messages.append(f"{name}: {content}")
                elif role == 'assistant':
                    formatted_messages.append(f"AI: {content}")
            
            if formatted_messages:
                context_parts.append("\n".join(formatted_messages))
            else:
                context_parts.append("No recent messages.")
        else:
            context_parts.append("No conversation history available.")
        
        return "\n".join(context_parts)
