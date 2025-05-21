from typing import Dict, Optional, List
import logging
from openai import OpenAI
from ..models.base import Message, BotConfig
from ..services.database_manager import DatabaseManager
from ..services.memory_manager import MemoryManager
from ..utils.llm_cache import LLMCache
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

class BasePipeline(ABC):
    def __init__(self, config: BotConfig):
        self.config = config
        self.client = OpenAI(api_key=config.openai_api_key)
        self.llm_cache = LLMCache(cache_dir="cache")
        
        # Initialize managers
        self.db_manager = DatabaseManager(config)
        self.memory_manager = MemoryManager(config)
    
    @abstractmethod
    def _create_message(self, message_data: Dict) -> Message:
        """Create a Message object from raw message data"""
        pass
    
    @abstractmethod
    def process_message(self, message_data: Dict, user_profile_dict: Dict[str, str]) -> Optional[str]:
        """Process a message and return a response"""
        pass
    
    def _analyze_recent_context(self, context: List[Dict], window: int = 5) -> Dict:
        """Analyze recent message context for better response generation"""
        recent_messages = context[-window:] if len(context) >= window else context
        
        # Extract recent message details
        message_details = []
        ai_responses = []
        user_messages = []
        
        for msg in recent_messages:
            if msg.get("role") == "system":
                continue
                
            content = msg.get("content", "")
            role = msg.get("role", "user")
            name = msg.get("name", "Unknown")
            timestamp = msg.get("ts", 0)
            
            message_details.append({
                "content": content,
                "role": role,
                "name": name,
                "timestamp": timestamp
            })
            
            if role == "assistant":
                ai_responses.append(content)
            else:
                user_messages.append(content)
        
        # Analyze message patterns
        message_patterns = {
            "ai_response_frequency": len(ai_responses) / len(message_details) if message_details else 0,
            "consecutive_ai_responses": self._count_consecutive_responses(message_details, "assistant"),
            "consecutive_user_messages": self._count_consecutive_responses(message_details, "user"),
            "last_ai_response": ai_responses[-1] if ai_responses else None,
            "last_user_message": user_messages[-1] if user_messages else None
        }
        
        # Analyze topic continuity
        topic_continuity = self._analyze_topic_continuity(message_details)
        
        return {
            "message_details": message_details,
            "message_patterns": message_patterns,
            "topic_continuity": topic_continuity
        }

    def _count_consecutive_responses(self, messages: List[Dict], role: str) -> int:
        """Count consecutive messages from a specific role"""
        count = 0
        for msg in reversed(messages):
            if msg["role"] == role:
                count += 1
            else:
                break
        return count

    def _analyze_topic_continuity(self, messages: List[Dict]) -> Dict:
        """Analyze topic continuity in recent messages"""
        if not messages:
            return {"continuity": "unknown", "topic_shift": False}
            
        try:
            # Get embeddings for messages
            embeddings = []
            for msg in messages:
                embedding = self.client.embeddings.create(
                    model="text-embedding-ada-002",
                    input=msg["content"]
                ).data[0].embedding
                embeddings.append(embedding)
            
            # Calculate similarities between consecutive messages
            import numpy as np
            similarities = []
            for i in range(len(embeddings) - 1):
                similarity = np.dot(embeddings[i], embeddings[i+1]) / (
                    np.linalg.norm(embeddings[i]) * np.linalg.norm(embeddings[i+1])
                )
                similarities.append(similarity)
            
            # Determine topic continuity
            avg_similarity = sum(similarities) / len(similarities) if similarities else 0
            if avg_similarity > 0.8:
                continuity = "high"
            elif avg_similarity > 0.6:
                continuity = "medium"
            else:
                continuity = "low"
            
            # Check for topic shift
            topic_shift = any(sim < 0.5 for sim in similarities)
            
            return {
                "continuity": continuity,
                "topic_shift": topic_shift,
                "avg_similarity": avg_similarity
            }
            
        except Exception as e:
            logger.error(f"Error analyzing topic continuity: {str(e)}")
            return {"continuity": "unknown", "topic_shift": False}

    def _generate_response(self, message: str, context: Dict) -> str:
        """Generate a response using OpenAI's API with enhanced context awareness"""
        # Analyze conversation context
        conversation_state = self._analyze_conversation_state(context)
        social_context = self._analyze_social_context(context)
        emotional_context = self._analyze_emotional_context(context)
        recent_context = self._analyze_recent_context(context)
        
        # Prepare system message with enhanced context
        system_message = f"""You are {self.personality.name}, {self.personality.description}

Current Conversation State:
- Active participants: {conversation_state['active_participants']}
- Conversation pace: {conversation_state['conversation_pace']}
- Topic focus: {conversation_state['topic_focus']}
- Team dynamics: {conversation_state['team_dynamics']}
- Conversation flow: {conversation_state['conversation_flow']}
- Response urgency: {conversation_state['response_urgency']}

Recent Context Analysis:
- Topic continuity: {recent_context['topic_continuity']['continuity']}
- Topic shift detected: {recent_context['topic_continuity']['topic_shift']}
- AI response frequency: {recent_context['message_patterns']['ai_response_frequency']:.2f}
- Consecutive AI responses: {recent_context['message_patterns']['consecutive_ai_responses']}
- Consecutive user messages: {recent_context['message_patterns']['consecutive_user_messages']}

Social Context:
- Conversation type: {social_context['conversation_type']}
- Social hierarchy: {social_context['social_hierarchy']}
- Group dynamics: {social_context['group_dynamics']}
- Power dynamics: {social_context['power_dynamics']}
- Cultural context: {social_context['cultural_context']}

Emotional Context:
- Overall mood: {emotional_context['mood']}
- Emotional intensity: {emotional_context['intensity']}
- Emotional triggers: {emotional_context['triggers']}
- Group sentiment: {emotional_context['group_sentiment']}
- Emotional needs: {emotional_context['emotional_needs']}

Guidelines:
1. Match the conversation pace:
   - For rapid exchanges: Be concise and quick
   - For moderate pace: Be balanced and thoughtful
   - For deliberate discussions: Be detailed and thorough

2. Consider recent context:
   - Maintain topic continuity when appropriate
   - Acknowledge topic shifts when they occur
   - Avoid responding too frequently
   - Let others contribute before responding again
   - Build on previous points naturally

3. Adapt your style:
   - Match the conversation's energy level
   - Use appropriate formality
   - Adjust response length to context
   - Build on others' ideas naturally

4. Consider social dynamics:
   - Respect team roles and relationships
   - Support group cohesion
   - Navigate power dynamics appropriately
   - Be culturally sensitive

5. Be emotionally intelligent:
   - Acknowledge and validate emotions
   - Respond to emotional needs
   - Maintain positive atmosphere
   - Show empathy and understanding

6. Add value:
   - Share relevant insights
   - Make helpful connections
   - Offer practical solutions
   - Support team goals

Remember to match the team's pace while maintaining quality and value in your responses. Consider the recent conversation flow and your previous responses to ensure natural interaction."""

        # Prepare messages for OpenAI with recent context
        messages = [
            {"role": "system", "content": system_message}
        ]
        
        # Add recent message history
        for msg in recent_context['message_details']:
            messages.append({
                "role": msg["role"],
                "content": msg["content"],
                "name": msg["name"]
            })
        
        # Add current message
        messages.append({
            "role": "user",
            "content": message
        })

        # Generate response with dynamic parameters
        response = self.client.chat.completions.create(
            model=self.config.chatgpt_model,
            messages=messages,
            temperature=self._get_temperature(conversation_state, social_context, emotional_context),
            max_tokens=self._get_max_tokens(conversation_state, social_context, emotional_context),
            presence_penalty=self._get_presence_penalty(conversation_state, social_context, emotional_context),
            frequency_penalty=self._get_frequency_penalty(conversation_state, social_context, emotional_context)
        )

        response_content = response.choices[0].message.content

        # Quality check the response
        if not self._is_quality_response(response_content, context):
            return None

        return response_content

    def _analyze_conversation_state(self, context: Dict) -> Dict:
        """Analyze the current state of the conversation with enhanced awareness"""
        if not context:
            return {
                'active_participants': 0,
                'conversation_pace': 'unknown',
                'topic_focus': 'unknown',
                'team_dynamics': 'unknown',
                'message_intervals': [],
                'conversation_flow': 'unknown',
                'engagement_patterns': {},
                'topic_evolution': [],
                'message_velocity': 0,
                'response_urgency': 'normal'
            }
        
        # Get unique participants and their engagement
        participants = {}
        for msg in context:
            if msg.get("role") != "system":
                user = msg.get("name", "Unknown")
                if user not in participants:
                    participants[user] = {
                        'message_count': 0,
                        'last_message_time': msg.get("ts", 0),
                        'message_intervals': []
                    }
                participants[user]['message_count'] += 1
                if participants[user]['last_message_time'] > 0:
                    interval = msg.get("ts", 0) - participants[user]['last_message_time']
                    participants[user]['message_intervals'].append(interval)
                participants[user]['last_message_time'] = msg.get("ts", 0)
        
        # Analyze message intervals and conversation flow
        message_intervals = []
        for i in range(1, len(context)):
            if context[i].get("role") != "system" and context[i-1].get("role") != "system":
                interval = context[i].get("ts", 0) - context[i-1].get("ts", 0)
                message_intervals.append(interval)
        
        # Calculate message velocity and determine response urgency
        if message_intervals:
            avg_interval = sum(message_intervals) / len(message_intervals)
            message_velocity = 60 / avg_interval if avg_interval > 0 else 0
            
            # Determine response urgency based on message velocity
            if avg_interval < 5:  # Messages coming in less than 5 seconds apart
                response_urgency = 'high'
            elif avg_interval < 15:  # Messages coming in less than 15 seconds apart
                response_urgency = 'medium'
            else:
                response_urgency = 'normal'
        else:
            message_velocity = 0
            response_urgency = 'normal'
        
        # Determine conversation flow with enhanced pace awareness
        if message_intervals:
            avg_interval = sum(message_intervals) / len(message_intervals)
            if avg_interval < 5:
                flow = "very_rapid"
            elif avg_interval < 15:
                flow = "rapid"
            elif avg_interval < 30:
                flow = "moderate"
            else:
                flow = "deliberate"
        else:
            flow = "unknown"
        
        # Analyze engagement patterns
        engagement_patterns = {}
        for user, data in participants.items():
            if data['message_intervals']:
                avg_interval = sum(data['message_intervals']) / len(data['message_intervals'])
                if avg_interval < 15:
                    pattern = "highly_engaged"
                elif avg_interval < 60:
                    pattern = "moderately_engaged"
                else:
                    pattern = "occasionally_engaged"
                engagement_patterns[user] = pattern
        
        # Analyze topic evolution
        topics = self._extract_topics(context)
        topic_evolution = []
        for i in range(0, len(topics), 3):
            topic_evolution.append(topics[i:i+3])
        
        # Enhanced conversation pace analysis
        recent_messages = context[-5:] if len(context) >= 5 else context
        time_span = recent_messages[-1].get("ts", 0) - recent_messages[0].get("ts", 0)
        
        # More nuanced pace determination
        if time_span < 15:
            pace = "very_rapid"
        elif time_span < 30:
            pace = "rapid"
        elif time_span < 60:
            pace = "moderate"
        elif time_span < 120:
            pace = "deliberate"
        else:
            pace = "slow"
        
        # Enhanced topic focus analysis
        topic_focus = self._analyze_topic_focus(topics, context)
        
        # Enhanced team dynamics analysis
        dynamics = self._analyze_team_dynamics(context, participants)
        
        return {
            'active_participants': len(participants),
            'conversation_pace': pace,
            'topic_focus': topic_focus,
            'team_dynamics': dynamics,
            'message_intervals': message_intervals,
            'conversation_flow': flow,
            'engagement_patterns': engagement_patterns,
            'topic_evolution': topic_evolution,
            'message_velocity': message_velocity,
            'response_urgency': response_urgency
        }
    
    def _analyze_topic_focus(self, topics: List[str], context: List[Dict]) -> str:
        """Analyze topic focus with enhanced awareness"""
        if not topics:
            return "unknown"
            
        # Calculate topic persistence
        topic_persistence = {}
        for topic in topics:
            if topic not in topic_persistence:
                topic_persistence[topic] = 0
            topic_persistence[topic] += 1
        
        # Determine focus based on topic distribution
        if len(topic_persistence) == 1:
            return "very_focused"
        elif len(topic_persistence) <= 2:
            return "focused"
        elif len(topic_persistence) <= 3:
            return "moderately_focused"
        else:
            return "diverse"
    
    def _analyze_team_dynamics(self, context: List[Dict], participants: Dict) -> str:
        """Analyze team dynamics with enhanced awareness"""
        if not participants:
            return "unknown"
            
        # Calculate participation distribution
        total_messages = sum(p['message_count'] for p in participants.values())
        participation_ratios = {
            user: data['message_count'] / total_messages 
            for user, data in participants.items()
        }
        
        # Determine dynamics based on participation patterns
        max_ratio = max(participation_ratios.values())
        if max_ratio > 0.5:
            return "dominated"
        elif max_ratio > 0.3:
            return "semi_balanced"
        else:
            return "balanced"
    
    def _get_temperature(self, conversation_state: Dict, social_context: Dict, emotional_context: Dict) -> float:
        """Get temperature based on enhanced context awareness"""
        base_temp = 0.7
        
        # Adjust based on response urgency
        if conversation_state['response_urgency'] == 'high':
            base_temp -= 0.2  # More focused for rapid responses
        elif conversation_state['response_urgency'] == 'medium':
            base_temp -= 0.1  # Slightly more focused for medium pace
        
        # Adjust based on conversation flow
        if conversation_state['conversation_flow'] == 'rapid_exchange':
            base_temp += 0.15
        elif conversation_state['conversation_flow'] == 'deliberate_discussion':
            base_temp -= 0.15
            
        # Adjust based on topic focus
        if conversation_state['topic_focus'] == 'very_focused':
            base_temp -= 0.1
        elif conversation_state['topic_focus'] == 'diverse':
            base_temp += 0.1
            
        # Adjust based on engagement patterns
        highly_engaged = sum(1 for pattern in conversation_state['engagement_patterns'].values() 
                           if pattern == 'highly_engaged')
        if highly_engaged > 1:
            base_temp += 0.1
            
        # Adjust based on emotional intensity
        if emotional_context['intensity'] == 'high':
            base_temp += 0.1
        elif emotional_context['intensity'] == 'low':
            base_temp -= 0.1
            
        return min(max(base_temp, 0.5), 0.9)
    
    def _get_max_tokens(self, conversation_state: Dict, social_context: Dict, emotional_context: Dict) -> int:
        """Get max tokens based on enhanced context awareness"""
        base_tokens = 150
        
        # Adjust based on response urgency
        if conversation_state['response_urgency'] == 'high':
            base_tokens -= 75  # Much shorter for rapid responses
        elif conversation_state['response_urgency'] == 'medium':
            base_tokens -= 25  # Slightly shorter for medium pace
        
        # Adjust based on conversation flow
        if conversation_state['conversation_flow'] == 'rapid_exchange':
            base_tokens -= 50
        elif conversation_state['conversation_flow'] == 'deliberate_discussion':
            base_tokens += 50
            
        # Adjust based on topic focus
        if conversation_state['topic_focus'] == 'very_focused':
            base_tokens += 50
        elif conversation_state['topic_focus'] == 'diverse':
            base_tokens -= 50
            
        # Adjust based on engagement patterns
        if any(pattern == 'highly_engaged' for pattern in conversation_state['engagement_patterns'].values()):
            base_tokens -= 30
            
        return min(max(base_tokens, 50), 300)
    
    def _get_presence_penalty(self, conversation_state: Dict, social_context: Dict, emotional_context: Dict) -> float:
        """Get presence penalty based on enhanced context awareness"""
        base_penalty = 0.6
        
        # Adjust based on response urgency
        if conversation_state['response_urgency'] == 'high':
            base_penalty += 0.2  # Higher penalty for rapid responses
        elif conversation_state['response_urgency'] == 'medium':
            base_penalty += 0.1  # Slightly higher for medium pace
        
        # Adjust based on conversation flow
        if conversation_state['conversation_flow'] == 'rapid_exchange':
            base_penalty += 0.2
        elif conversation_state['conversation_flow'] == 'deliberate_discussion':
            base_penalty -= 0.2
            
        # Adjust based on topic evolution
        if len(conversation_state['topic_evolution']) > 2:
            base_penalty += 0.1
            
        # Adjust based on team dynamics
        if conversation_state['team_dynamics'] == 'dominated':
            base_penalty -= 0.1
            
        return min(max(base_penalty, 0.3), 0.9)
    
    def _get_frequency_penalty(self, conversation_state: Dict, social_context: Dict, emotional_context: Dict) -> float:
        """Get frequency penalty based on enhanced context awareness"""
        base_penalty = 0.6
        
        # Adjust based on response urgency
        if conversation_state['response_urgency'] == 'high':
            base_penalty += 0.2  # Higher penalty for rapid responses
        elif conversation_state['response_urgency'] == 'medium':
            base_penalty += 0.1  # Slightly higher for medium pace
        
        # Adjust based on message intervals
        if conversation_state['message_intervals']:
            avg_interval = sum(conversation_state['message_intervals']) / len(conversation_state['message_intervals'])
            if avg_interval < 10:
                base_penalty += 0.2
            elif avg_interval > 60:
                base_penalty -= 0.2
                
        # Adjust based on engagement patterns
        if any(pattern == 'highly_engaged' for pattern in conversation_state['engagement_patterns'].values()):
            base_penalty += 0.1
            
        return min(max(base_penalty, 0.3), 0.9)
    
    def _save_response(self, response_content: str, message: Message, user_profile_dict: Dict[str, str]) -> None:
        """Save bot response to databases and memory"""
        try:
            # Create response message
            response_msg = Message(
                user_id="assistant",
                channel_name=message.channel_name,
                content=response_content,
                ts=message.ts + 0.000001,
                role="assistant"
            )
            
            # Save to database
            self.db_manager.save_message(response_msg)
            
            # Add to memory
            self.memory_manager.add_message(response_msg, user_profile_dict)
            
            # Save context history
            context = self.memory_manager.get_context(message.channel_name)
            self.db_manager.save_context_history(
                message=message,
                context=context,
                response=response_content,
                response_type="responded"
            )
            
        except Exception as e:
            logger.error(f"Error saving response: {str(e)}", exc_info=True)

    def _get_recent_messages(self, context: List[Dict], window: int = 5) -> List[Dict]:
        """Get recent messages from context"""
        return [msg for msg in context[-window:] if msg.get("role") != "system"]

    def _is_similar_to_recent(self, message: str, recent_messages: List[Dict], similarity_threshold: float = 0.8) -> bool:
        """Check if message is too similar to recent messages"""
        if not recent_messages:
            return False

        # Extract content from recent messages
        recent_contents = [msg.get("content", "") for msg in recent_messages]
        
        # Calculate similarity scores
        for recent_content in recent_contents:
            similarity = self._calculate_similarity(message, recent_content)
            if similarity > similarity_threshold:
                return True
        
        return False

    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate similarity between two texts using OpenAI embeddings"""
        try:
            # Get embeddings for both texts
            embedding1 = self.client.embeddings.create(
                model="text-embedding-ada-002",
                input=text1
            ).data[0].embedding
            
            embedding2 = self.client.embeddings.create(
                model="text-embedding-ada-002",
                input=text2
            ).data[0].embedding
            
            # Calculate cosine similarity
            import numpy as np
            similarity = np.dot(embedding1, embedding2) / (np.linalg.norm(embedding1) * np.linalg.norm(embedding2))
            return float(similarity)
        except Exception as e:
            logger.error(f"Error calculating similarity: {str(e)}")
            return 0.0

    def _is_quality_response(self, response: str, context: Dict) -> bool:
        """Check if response meets quality standards with enhanced context awareness"""
        if not response:
            return False

        # Get recent context
        recent_context = self._analyze_recent_context(context)
        
        # Check for minimum length
        if len(response.split()) < 3:
            return False

        # Check for repetition
        words = response.lower().split()
        if len(set(words)) / len(words) < 0.7:  # If more than 30% words are repeated
            return False

        # Check if response adds new value
        if recent_context['message_patterns']['last_ai_response']:
            similarity = self._calculate_similarity(response, recent_context['message_patterns']['last_ai_response'])
            if similarity > 0.7:  # If too similar to last AI response
                return False

        # Check for common filler phrases
        filler_phrases = [
            "i think", "in my opinion", "as i said", "as mentioned",
            "to be honest", "to be fair", "to be clear", "to be specific",
            "let me know", "what do you think", "what are your thoughts"
        ]
        if any(phrase in response.lower() for phrase in filler_phrases):
            return False

        # Check if response maintains topic continuity
        if not recent_context['topic_continuity']['topic_shift']:
            last_user_message = recent_context['message_patterns']['last_user_message']
            if last_user_message:
                similarity = self._calculate_similarity(response, last_user_message)
                if similarity < 0.3:  # If response is too different from current topic
                    return False

        return True

    def _should_respond_in_rapid_sequence(self, context: Dict) -> bool:
        """Determine if AI should respond during rapid message sequences"""
        conversation_state = self._analyze_conversation_state(context)
        
        if not conversation_state['rapid_message_sequence']:
            return True
            
        # Get recent messages
        recent_messages = self._get_recent_messages(context, window=5)
        
        # Check if there's a direct question or mention
        last_message = recent_messages[-1] if recent_messages else None
        if last_message and self._is_direct_question_or_mention(last_message.get("content", "")):
            return True
            
        # Check if AI's last response was more than 3 messages ago
        ai_responses = [msg for msg in recent_messages if msg.get("role") == "assistant"]
        if not ai_responses:
            return True
            
        # Check if the topic has significantly changed
        if self._has_topic_shifted(recent_messages):
            return True
            
        return False

    def _is_direct_question_or_mention(self, message: str) -> bool:
        """Check if message is a direct question or mention"""
        # Check for direct questions
        if "?" in message:
            return True
            
        # Check for direct mentions
        mention_patterns = [
            r"@\w+",  # @mentions
            r"hey\s+\w+",  # "hey [name]"
            r"hi\s+\w+",   # "hi [name]"
            r"hello\s+\w+" # "hello [name]"
        ]
        
        import re
        for pattern in mention_patterns:
            if re.search(pattern, message.lower()):
                return True
                
        return False

    def _has_topic_shifted(self, recent_messages: List[Dict]) -> bool:
        """Check if conversation topic has significantly shifted"""
        if len(recent_messages) < 3:
            return True
            
        # Get embeddings for messages
        try:
            embeddings = []
            for msg in recent_messages[-3:]:
                embedding = self.client.embeddings.create(
                    model="text-embedding-ada-002",
                    input=msg.get("content", "")
                ).data[0].embedding
                embeddings.append(embedding)
            
            # Calculate similarity between first and last message
            import numpy as np
            similarity = np.dot(embeddings[0], embeddings[-1]) / (
                np.linalg.norm(embeddings[0]) * np.linalg.norm(embeddings[-1])
            )
            
            # If similarity is low, topic has shifted
            return similarity < 0.7
            
        except Exception as e:
            logger.error(f"Error checking topic shift: {str(e)}")
            return True

    def process_message(self, message_data: Dict, user_profile_dict: Dict[str, str]) -> Optional[str]:
        """Process a message with enhanced rapid message handling"""
        try:
            # Create message object
            message = self._create_message(message_data)
            
            # Save message to database
            self.db_manager.save_message(message)
            
            # Add to memory
            self.memory_manager.add_message(message, user_profile_dict)
            
            # Get context
            context = self.memory_manager.get_context(message.channel_name)
            
            # Check if we should respond in rapid sequence
            if not self._should_respond_in_rapid_sequence(context):
                return None
            
            # Generate response
            response = self._generate_response(message.content, context)
            
            # Only save and return response if it meets quality standards
            if response:
                self._save_response(response, message, user_profile_dict)
                return response
            
            return None
            
        except Exception as e:
            logger.error(f"Error processing message: {str(e)}", exc_info=True)
            return None 