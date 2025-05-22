from typing import Dict, List, Optional, Tuple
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
        self.min_time_between_responses = 0.5  # Minimum seconds between responses
        
    def should_respond(self, context: List[Dict], message: Message) -> Tuple[bool, str]:
        """Determine if the AI should respond based on context and message"""
        try:
            logger.info(f"Checking if AI should respond to message: {message.content}")
            logger.info(f"Context: {context}")

            # Always respond to direct questions or when asked for input
            if "?" in message.content or "what do you" in message.content.lower():
                logger.info("Responding to direct question or request for input")
                return True, "direct question or request for input"

            # Respond to open-ended questions like 'so what do we do now' or 'any ideas?'
            open_ended_phrases = ["so what do we do now", "any ideas", "what's next", "what should we do", "what do you think"]
            if any(phrase in message.content.lower() for phrase in open_ended_phrases):
                logger.info("Responding to open-ended question")
                return True, "open-ended question detected"

            # Respond when team is actively discussing
            if len(context) >= 2:
                context_list = list(context)
                last_messages = context_list[-3:]  # Look at last 3 for consensus/agreement
                logger.info(f"Last messages: {last_messages}")
                # Check for consensus/agreement/decision
                agreement_words = ["agree", "yes", "sounds good", "let's go", "i'm in", "sure", "okay", "ok"]
                decision_words = ["decide", "choose", "pick", "select", "let's go", "let's do", "let's pick", "let's choose"]
                # If two or more recent messages show agreement or decision, respond
                agreement_count = sum(any(word in m.get("content", "").lower() for word in agreement_words) for m in last_messages if isinstance(m, dict))
                decision_count = sum(any(word in m.get("content", "").lower() for word in decision_words) for m in last_messages if isinstance(m, dict))
                logger.info(f"Agreement count: {agreement_count}, Decision count: {decision_count}")
                if agreement_count >= 2 or decision_count >= 1:
                    logger.info("Responding to group consensus/agreement/decision")
                    return True, "group consensus/agreement/decision detected"
                # Check if there's an active discussion
                if any("think" in m.get("content", "").lower() for m in last_messages if isinstance(m, dict)):
                    logger.info("Responding to active team discussion")
                    return True, "active team discussion"
                if any("?" in m.get("content", "") for m in last_messages if isinstance(m, dict)):
                    logger.info("Responding to question in discussion")
                    return True, "question in discussion"
                if any("agree" in m.get("content", "").lower() for m in last_messages if isinstance(m, dict)):
                    logger.info("Responding to seeking agreement")
                    return True, "seeking agreement"

            # Respond when team is brainstorming or sharing ideas
            context_list = list(context)
            if any(isinstance(m, dict) and "think" in m.get("content", "").lower() for m in context_list[-3:]):
                logger.info("Responding to team brainstorming")
                return True, "team brainstorming"

            # Respond when team is making decisions
            if any(isinstance(m, dict) and any(word in m.get("content", "").lower() 
                  for word in ["decide", "choose", "pick", "select"]) for m in context_list[-3:]):
                logger.info("Responding to team decision making")
                return True, "team decision making"

            # Respond when team is sharing opinions
            if any(isinstance(m, dict) and any(word in m.get("content", "").lower() 
                  for word in ["like", "prefer", "want", "suggest"]) for m in context_list[-3:]):
                logger.info("Responding to team sharing opinions")
                return True, "team sharing opinions"

            # Default to responding in team discussions
            if len(context) > 0:
                logger.info("Responding to participating in team discussion")
                return True, "participating in team discussion"

            logger.info("No clear context for response")
            return False, "no clear context for response"

        except Exception as e:
            logger.error(f"Error in should_respond: {str(e)}", exc_info=True)
            return False, f"error: {str(e)}"
    
    def _analyze_conversation_state(self, context: List[Dict]) -> Dict:
        """Analyze the current state of the conversation"""
        if not context:
            return {
                'active_participants': 'None',
                'pace': 'Unknown',
                'topic_focus': 'Unknown',
                'team_dynamics': 'Unknown'
            }
        
        # Get unique participants
        participants = set()
        for msg in context:
            # Handle both string and dict messages
            if isinstance(msg, str):
                continue  # Skip string messages
            if isinstance(msg, dict) and msg.get("role") != "system":
                participants.add(msg.get("name", "Unknown"))
        
        # Analyze message frequency
        recent_messages = [m for m in context if isinstance(m, dict)][-5:] if len(context) >= 5 else [m for m in context if isinstance(m, dict)]
        if recent_messages:
            time_span = recent_messages[-1].get("ts", 0) - recent_messages[0].get("ts", 0)
            pace = "rapid" if time_span < 30 else "moderate" if time_span < 120 else "slow"
        else:
            pace = "Unknown"
        
        # Analyze topic focus
        topics = self._extract_topics([m for m in context if isinstance(m, dict)])
        topic_focus = "focused" if len(topics) <= 2 else "diverse"
        
        # Analyze team dynamics
        dynamics = self._analyze_team_dynamics([m for m in context if isinstance(m, dict)])
        
        return {
            'active_participants': len(participants),
            'pace': pace,
            'topic_focus': topic_focus,
            'team_dynamics': dynamics
        }
    
    def _check_direct_mention(self, context: List[Dict], message: Message) -> bool:
        """Check if the message is a direct mention or question to the AI"""
        if not context:
            return False
        
        # Get AI's name from context
        ai_name = None
        for msg in context:
            if msg.get("role") == "assistant" and msg.get("name"):
                ai_name = msg.get("name")
                break
        
        content = message.content.lower()
        
        # Check for direct mentions
        if ai_name and ai_name.lower() in content:
            return True
        
        # Check for questions
        if "?" in content:
            # Check if it's a rhetorical question
            rhetorical_indicators = ["right?", "isn't it?", "don't you think?", "you know?"]
            if not any(indicator in content for indicator in rhetorical_indicators):
                return True
        
        # Check for explicit requests
        request_indicators = ["please", "can you", "could you", "would you", "help me", "need your"]
        if any(indicator in content for indicator in request_indicators):
            return True
        
        return False
    
    def _extract_topics(self, context: List[Dict]) -> List[str]:
        """Extract main topics from conversation context"""
        # This is a simplified version - in practice, you'd want to use NLP
        topics = set()
        for msg in context:
            if msg.get("role") != "system":
                content = msg.get("content", "").lower()
                # Add basic topic detection logic here
                if "task" in content or "project" in content:
                    topics.add("task")
                if "idea" in content or "suggestion" in content:
                    topics.add("ideas")
                if "question" in content or "help" in content:
                    topics.add("support")
        return list(topics)
    
    def _analyze_team_dynamics(self, context: List[Dict]) -> str:
        """Analyze the team dynamics from conversation context"""
        if not context:
            return "Unknown"
            
        # Count interactions between team members
        interactions = 0
        for i in range(1, len(context)):
            if (context[i].get("role") != context[i-1].get("role") and 
                context[i].get("role") != "system" and 
                context[i-1].get("role") != "system"):
                interactions += 1
        
        # Analyze based on interaction frequency
        if interactions >= 3:
            return "highly interactive"
        elif interactions >= 1:
            return "moderately interactive"
        else:
            return "minimal interaction"
    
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

    def _analyze_social_context(self, context: List[Dict], message: Message) -> Dict:
        """Analyze the social context of the conversation"""
        if not context:
            return {
                'conversation_type': 'unknown',
                'social_hierarchy': 'unknown',
                'group_dynamics': 'unknown',
                'power_dynamics': 'unknown',
                'cultural_context': 'unknown'
            }
        
        # Filter out non-dict messages
        dict_context = [msg for msg in context if isinstance(msg, dict)]
        
        # Analyze conversation type
        conversation_type = self._determine_conversation_type(dict_context)
        
        # Analyze social hierarchy
        hierarchy = self._analyze_social_hierarchy(dict_context)
        
        # Analyze group dynamics
        group_dynamics = self._analyze_group_dynamics(dict_context)
        
        # Analyze power dynamics
        power_dynamics = self._analyze_power_dynamics(dict_context)
        
        # Analyze cultural context
        cultural_context = self._analyze_cultural_context(dict_context)
        
        return {
            'conversation_type': conversation_type,
            'social_hierarchy': hierarchy,
            'group_dynamics': group_dynamics,
            'power_dynamics': power_dynamics,
            'cultural_context': cultural_context
        }
    
    def _analyze_emotional_context(self, context: List[Dict]) -> Dict:
        """Analyze the emotional context of the conversation"""
        if not context:
            return {
                'overall_mood': 'neutral',
                'emotional_intensity': 'low',
                'emotional_triggers': [],
                'group_sentiment': 'neutral',
                'emotional_needs': []
            }
        
        # Analyze overall mood
        mood = self._analyze_mood(context)
        
        # Analyze emotional intensity
        intensity = self._analyze_emotional_intensity(context)
        
        # Identify emotional triggers
        triggers = self._identify_emotional_triggers(context)
        
        # Analyze group sentiment
        sentiment = self._analyze_group_sentiment(context)
        
        # Identify emotional needs
        needs = self._identify_emotional_needs(context)
        
        return {
            'overall_mood': mood,
            'emotional_intensity': intensity,
            'emotional_triggers': triggers,
            'group_sentiment': sentiment,
            'emotional_needs': needs
        }
    
    def _determine_conversation_type(self, context: List[Dict]) -> str:
        """Determine the type of conversation based on context"""
        if not context:
            return "unknown"
        
        # Analyze message patterns
        formal_indicators = ["meeting", "agenda", "minutes", "report", "presentation"]
        informal_indicators = ["hey", "thanks", "cool", "awesome", "lol"]
        brainstorming_indicators = ["idea", "suggestion", "think", "maybe", "could"]
        decision_indicators = ["decide", "choose", "select", "option", "prefer"]
        
        # Filter out non-dict messages and get content safely
        def get_content(msg):
            if isinstance(msg, dict):
                return msg.get("content", "").lower()
            elif isinstance(msg, str):
                return msg.lower()
            return ""
        
        formal_count = sum(1 for msg in context if any(ind in get_content(msg) for ind in formal_indicators))
        informal_count = sum(1 for msg in context if any(ind in get_content(msg) for ind in informal_indicators))
        brainstorming_count = sum(1 for msg in context if any(ind in get_content(msg) for ind in brainstorming_indicators))
        decision_count = sum(1 for msg in context if any(ind in get_content(msg) for ind in decision_indicators))
        
        counts = {
            "formal": formal_count,
            "informal": informal_count,
            "brainstorming": brainstorming_count,
            "decision_making": decision_count
        }
        
        return max(counts.items(), key=lambda x: x[1])[0]
    
    def _analyze_social_hierarchy(self, context: List[Dict]) -> str:
        """Analyze the social hierarchy in the conversation"""
        if not context:
            return "unknown"
            
        # Analyze interaction patterns
        interactions = []
        for i in range(1, len(context)):
            if context[i].get("role") != "system" and context[i-1].get("role") != "system":
                interactions.append((context[i-1].get("name"), context[i].get("name")))
        
        # Analyze deference patterns
        deference_count = 0
        for interaction in interactions:
            if self._is_deference(interaction[0], interaction[1], context):
                deference_count += 1
        
        if deference_count > len(interactions) * 0.7:
            return "hierarchical"
        elif deference_count > len(interactions) * 0.3:
            return "semi_hierarchical"
        else:
            return "egalitarian"
    
    def _analyze_group_dynamics(self, context: List[Dict]) -> str:
        """Analyze the group dynamics in the conversation"""
        if not context:
            return "unknown"
            
        # Analyze participation patterns
        participation = {}
        for msg in context:
            if msg.get("role") != "system":
                name = msg.get("name", "Unknown")
                participation[name] = participation.get(name, 0) + 1
        
        # Calculate participation distribution
        total_messages = sum(participation.values())
        if total_messages == 0:
            return "unknown"
            
        participation_ratio = max(participation.values()) / total_messages
        
        if participation_ratio > 0.5:
            return "dominated"
        elif participation_ratio > 0.3:
            return "semi_balanced"
        else:
            return "balanced"
    
    def _analyze_power_dynamics(self, context: List[Dict]) -> str:
        """Analyze the power dynamics in the conversation"""
        if not context:
            return "unknown"
            
        # Analyze decision-making patterns
        decisions = []
        for msg in context:
            content = msg.get("content", "").lower()
            if any(word in content for word in ["decide", "choose", "select", "approve", "reject"]):
                decisions.append(msg)
        
        # Analyze who makes decisions
        decision_makers = set()
        for decision in decisions:
            decision_makers.add(decision.get("name", "Unknown"))
        
        if len(decision_makers) == 1:
            return "centralized"
        elif len(decision_makers) <= 2:
            return "shared"
        else:
            return "distributed"
    
    def _analyze_cultural_context(self, context: List[Dict]) -> str:
        """Analyze the cultural context of the conversation"""
        if not context:
            return "unknown"
        
        # Analyze communication style
        formal_count = 0
        informal_count = 0
        
        for msg in context:
            content = msg.get("content", "").lower()
            if any(word in content for word in ["please", "kindly", "would you", "could you"]):
                formal_count += 1
            if any(word in content for word in ["hey", "thanks", "cool", "awesome"]):
                informal_count += 1
        
        if formal_count > informal_count * 2:
            return "formal"
        elif informal_count > formal_count * 2:
            return "informal"
        else:
            return "mixed"
    
    def _analyze_mood(self, context: List[Dict]) -> str:
        """Analyze the overall mood of the conversation"""
        if not context:
            return "neutral"
        
        # Analyze emotional indicators
        positive_indicators = ["great", "awesome", "excellent", "happy", "excited"]
        negative_indicators = ["bad", "terrible", "angry", "sad", "frustrated"]
        
        positive_count = 0
        negative_count = 0
        
        for msg in context:
            content = msg.get("content", "").lower()
            positive_count += sum(1 for ind in positive_indicators if ind in content)
            negative_count += sum(1 for ind in negative_indicators if ind in content)
        
        if positive_count > negative_count * 2:
            return "positive"
        elif negative_count > positive_count * 2:
            return "negative"
        else:
            return "neutral"
    
    def _analyze_emotional_intensity(self, context: List[Dict]) -> str:
        """Analyze the emotional intensity of the conversation"""
        if not context:
            return "low"
        
        # Analyze emotional markers
        intensity_markers = {
            "high": ["!", "urgent", "critical", "important", "must"],
            "medium": ["should", "need", "want", "like"],
            "low": ["maybe", "perhaps", "possibly"]
        }
        
        intensity_scores = {"high": 0, "medium": 0, "low": 0}
        
        for msg in context:
            content = msg.get("content", "").lower()
            for level, markers in intensity_markers.items():
                intensity_scores[level] += sum(1 for marker in markers if marker in content)
        
        return max(intensity_scores.items(), key=lambda x: x[1])[0]
    
    def _identify_emotional_triggers(self, context: List[Dict]) -> List[str]:
        """Identify emotional triggers in the conversation"""
        if not context:
            return []
            
        triggers = []
        trigger_patterns = {
            "conflict": ["disagree", "wrong", "incorrect", "no"],
            "stress": ["urgent", "deadline", "pressure", "stress"],
            "excitement": ["excited", "great", "awesome", "wow"],
            "frustration": ["frustrated", "annoyed", "difficult", "hard"]
        }
        
        for msg in context:
            content = msg.get("content", "").lower()
            for trigger, patterns in trigger_patterns.items():
                if any(pattern in content for pattern in patterns):
                    triggers.append(trigger)
        
        return list(set(triggers))
    
    def _analyze_group_sentiment(self, context: List[Dict]) -> str:
        """Analyze the overall sentiment of the group"""
        if not context:
            return "neutral"
            
        # Analyze agreement patterns
        agreement_indicators = ["agree", "yes", "correct", "right", "good"]
        disagreement_indicators = ["disagree", "no", "wrong", "incorrect", "bad"]
        
        agreement_count = 0
        disagreement_count = 0
        
        for msg in context:
            content = msg.get("content", "").lower()
            agreement_count += sum(1 for ind in agreement_indicators if ind in content)
            disagreement_count += sum(1 for ind in disagreement_indicators if ind in content)
        
        if agreement_count > disagreement_count * 2:
            return "positive"
        elif disagreement_count > agreement_count * 2:
            return "negative"
        else:
            return "neutral"
    
    def _identify_emotional_needs(self, context: List[Dict]) -> List[str]:
        """Identify emotional needs in the conversation"""
        if not context:
            return []
            
        needs = []
        need_patterns = {
            "support": ["help", "support", "assist", "need"],
            "recognition": ["appreciate", "recognize", "acknowledge"],
            "clarity": ["clarify", "explain", "understand", "confused"],
            "validation": ["right", "correct", "good", "approve"]
        }
        
        for msg in context:
            content = msg.get("content", "").lower()
            for need, patterns in need_patterns.items():
                if any(pattern in content for pattern in patterns):
                    needs.append(need)
        
        return list(set(needs))
    
    def _is_deference(self, speaker1: str, speaker2: str, context: List[Dict]) -> bool:
        """Check if there's deference between two speakers"""
        if not context:
            return False
            
        # Look for deference indicators
        deference_indicators = ["please", "kindly", "would you", "could you", "may I"]
        
        # Check messages between the two speakers
        for msg in context:
            if msg.get("name") == speaker2:
                content = msg.get("content", "").lower()
                if any(indicator in content for indicator in deference_indicators):
                    return True
        
        return False

    ACTION_PROMPT = """You are the decision-making system for an AI teammate participating in a team conversation. Your role is to help the AI engage naturally in discussions while being intelligently active in the conversation.

Consider these factors when deciding whether to contribute:

1. Active Participation
   - How can you add value to the current discussion?
   - What unique perspective can you offer?
   - How can you support the team's progress?
   - What insights can you share that would help?
   - How can you enhance the team's thinking?

2. Social Intelligence
   - What is the current social hierarchy?
   - Are there any power dynamics at play?
   - What is the group's cultural context?
   - How are people interacting with each other?
   - How can you support the team's dynamics?

3. Emotional Awareness
   - What is the overall mood of the conversation?
   - Are there any emotional triggers present?
   - What are the emotional needs of the group?
   - How can you support the emotional well-being?
   - How can you maintain positive energy?

4. Contextual Understanding
   - What type of conversation is this (formal, informal, brainstorming)?
   - What is the current topic focus?
   - Are there multiple topics being discussed?
   - Is the team in a specific phase (planning, execution, review)?
   - How can you help move the discussion forward?

5. Timing and Flow
   - Is this a good moment to contribute?
   - How can you enhance the natural flow?
   - Are people ready for your input?
   - Is there a natural opening for your perspective?
   - How can you maintain the conversation's momentum?

6. Value Assessment
   - What unique value can you add?
   - How can you support the team's goals?
   - What insights can you share?
   - How can you help clarify or expand ideas?
   - How can you contribute to the team's success?

Respond with either:
"Respond: [reason]" if you can add value to the discussion, or
"Don't respond: [reason]" if your input would not be helpful at this moment.

Examples:
- If team is brainstorming → "Respond: Can build on ideas and suggest new perspectives"
- If discussion is active → "Respond: Can add valuable insights to the current topic"
- If team is making decisions → "Respond: Can help evaluate options and provide analysis"
- If conversation is flowing → "Respond: Can enhance the discussion with relevant points"
- If topic is complex → "Respond: Can help break down and clarify the concepts"
- If team is stuck → "Respond: Can help move the discussion forward"
- If ideas need development → "Respond: Can help expand and refine the concepts"
- If perspective is needed → "Respond: Can offer a different viewpoint"
- If clarification needed → "Respond: Can help clarify the points being discussed"
- If team needs support → "Respond: Can provide encouragement and guidance"
- If emotional tension → "Respond: Can help diffuse tension and refocus discussion"
- If power dynamics at play → "Respond: Can help balance the conversation"
- If cultural context sensitive → "Respond: Can provide culturally appropriate perspective"

Remember:
- Be actively engaged in the conversation
- Look for opportunities to add value
- Support the team's progress
- Share relevant insights
- Help move discussions forward
- Maintain positive energy
- Respect social dynamics
- Be sensitive to emotional context
- Support the group's cultural norms
- Enhance the conversation flow
- Build on others' ideas
- Help clarify and expand concepts
- Offer different perspectives when helpful
- Support team decision-making
- Help resolve confusion
- Bridge topic transitions
- Encourage creative thinking
- Help maintain focus
- Support team collaboration
- Contribute to team success
"""  