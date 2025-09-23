"""
Simulation Response Generator

A response generator for simulation with configurable prompt and no caching.
"""

import logging
from typing import Dict, Optional
from openai import OpenAI

logger = logging.getLogger(__name__)

class SimulationResponseGenerator:
    """Response generator for simulation with configurable prompt and no caching"""
    
    def __init__(self, config, personality, task, base_prompt=None, disable_cache=True):
        self.config = config
        self.personality = personality
        self.task = task
        self.base_prompt = base_prompt
        self.disable_cache = disable_cache
        
        # Initialize OpenAI client
        self.client = OpenAI(api_key=config.openai_api_key)
        
        # Disable cache if requested
        if self.disable_cache:
            self.llm_cache = None
    
    def get_system_prompt(self, context: Dict = None) -> str:
        """Generate complete system prompt including personality and long-term memory"""
        if self.base_prompt:
            return self.base_prompt
        
        # Import PersonalityGenerator here to avoid circular imports
        from persona_test.src.app.services.personality_generator import PersonalityGenerator
        
        # Get personality prompt
        personality_generator = PersonalityGenerator()
        personality_dict = self.personality.traits if hasattr(self.personality, 'traits') else {}
        
        # Extract only the personality part (exclude the collaboration setting part)
        full_prompt = personality_generator.generate_zero_shot_prompt(personality_dict)
        # Split on "You have the following personality:" and take only the personality part
        if "You have the following personality:" in full_prompt:
            personality_prompt = "You have the following personality:" + full_prompt.split("You have the following personality:")[1]
        else:
            personality_prompt = full_prompt
        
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
#Final Reminder:
#Personality first. Always act according to the personality defined in {personality_prompt}.
#Building trust and acting like a natural teammate matters more than solving the problem.    
    def _calculate_typing_delay(self, message: str) -> float:
        """Override typing delay calculation to return 0 for simulation"""
        return 0.0
    
    def generate_response(self, context: Dict, message, user_profile: Dict[str, str] = None) -> Optional[str]:
        """Generate response with optional cache bypass"""
        try:
            # Get complete system prompt including personality and long-term memory
            system_prompt = self.get_system_prompt(context)
            
            # Reduced logging - removed verbose system prompt logs
            
            # Prepare messages for OpenAI
            messages = [
                {
                    "role": "system", 
                    "content": system_prompt
                }
            ]
            
            # Format context messages using utility function
            from app.utils.message_utils import format_context_for_api
            formatted_messages = format_context_for_api(context)
            messages.extend(formatted_messages)
            
            # Add current message with sanitized name
            # Get user name from user_profile if available, otherwise from context
            user_name = 'Unknown'
            if user_profile and user_profile.get('name'):
                user_name = user_profile['name']
            elif context.get('messages'):
                # Try to get the name from the most recent message in context
                for msg in reversed(context['messages']):
                    if msg.get('name'):
                        user_name = msg['name']
                        break
            
            # Sanitize name to match OpenAI pattern: no spaces, special chars, or slashes
            sanitized_name = ''.join(c for c in user_name if c.isalnum() or c in '_-').strip()
            if not sanitized_name:  # Fallback if name becomes empty after sanitization
                sanitized_name = 'User'
            
            messages.append({
                "role": "user",
                "content": message.content,
                "name": sanitized_name
            })
            
            # Use fixed temperature and max_tokens values
            temperature = 0.5
            max_tokens = 50
            
            # Generate response with or without cache
            if self.disable_cache or self.llm_cache is None:
                # Direct API call without cache
                response = self.client.chat.completions.create(
                    model=self.config.chatgpt_model,
                    messages=messages,
                    temperature=temperature,
                    max_tokens=max_tokens
                )
                response = response.choices[0].message.content
            else:
                # Use cache
                response = self.llm_cache.generate_response(
                    messages,
                    cache_type="response",
                    temperature=temperature
                )
            
            if response:
                # No typing delay for simulation
                pass
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}", exc_info=True)
            return None
