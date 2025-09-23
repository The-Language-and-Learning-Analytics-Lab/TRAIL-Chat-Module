#!/usr/bin/env python3
"""
Demo script for the SimulationPipeline that works without full app dependencies.

This script creates a minimal version of the simulation pipeline for demonstration purposes.
"""

import csv
import json
import logging
import time
from typing import Dict, List, Optional
from pathlib import Path

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class MockPersonality:
    """Mock personality class for demo purposes"""
    
    def __init__(self, name: str, traits: Dict[str, float]):
        self.name = name
        self.traits = traits
    
    def get_trait(self, trait_name: str) -> float:
        return self.traits.get(trait_name, 0.5)

class MockActionManager:
    """Mock action manager that always decides to respond"""
    
    def __init__(self, personality):
        self.personality = personality
    
    def should_respond(self, context: List[Dict]) -> bool:
        # Simple logic: respond if there are user messages in context
        user_messages = [msg for msg in context if msg.get('role') == 'user']
        return len(user_messages) > 0

class MockResponseGenerator:
    """Mock response generator that creates simple responses"""
    
    def __init__(self, personality, task: str):
        self.personality = personality
        self.task = task
    
    def generate_response(self, context: List[Dict], message: Dict) -> str:
        # Simple response generation based on personality traits
        assertiveness = self.personality.get_trait('assertiveness')
        empathy = self.personality.get_trait('empathy')
        analytical = self.personality.get_trait('analytical')
        
        # Generate different types of responses based on traits
        if analytical > 0.7:
            return "Let me analyze this systematically. Based on the discussion, I think we should consider the following approach..."
        elif empathy > 0.7:
            return "I understand your concerns. That's a great point, and I think we should explore this further together."
        elif assertiveness > 0.7:
            return "I agree with your assessment. Let's move forward with this plan and address any challenges as they come up."
        else:
            return "That's an interesting perspective. What do you think would be the best way to proceed?"

class DemoSimulationPipeline:
    """Demo version of the simulation pipeline"""
    
    def __init__(self, personality: Optional[MockPersonality] = None, task: str = None):
        self.task = task or "You are participating in a team conversation. Be helpful and collaborative."
        
        # Initialize personality
        if personality:
            self.personality = personality
        else:
            self.personality = MockPersonality(
                name="Default",
                traits={
                    'assertiveness': 0.6,
                    'empathy': 0.7,
                    'analytical': 0.5
                }
            )
        
        # Initialize managers
        self.action_manager = MockActionManager(self.personality)
        self.response_generator = MockResponseGenerator(self.personality, self.task)
        
        # Conversation state
        self.conversation_history: List[Dict] = []
        self.ai_responses: List[Dict] = []
    
    def load_conversation_from_csv(self, csv_path: str) -> List[Dict]:
        """Load conversation data from CSV file"""
        conversation = []
        
        try:
            with open(csv_path, 'r', encoding='utf-8') as file:
                reader = csv.DictReader(file)
                
                for row in reader:
                    try:
                        ts = float(row.get('timestamp', time.time()))
                    except (ValueError, TypeError):
                        ts = time.time()
                    
                    message = {
                        'timestamp': ts,
                        'user_id': row.get('user_id', 'unknown'),
                        'user_name': row.get('user_name', 'Unknown User'),
                        'content': row.get('content', ''),
                        'role': row.get('role', 'user')
                    }
                    conversation.append(message)
                    
            logger.info(f"Loaded {len(conversation)} messages from {csv_path}")
            return conversation
            
        except Exception as e:
            logger.error(f"Error loading conversation from CSV: {str(e)}")
            return []
    
    def simulate_conversation(self, conversation: List[Dict], ai_insertion_points: Optional[List[int]] = None) -> List[Dict]:
        """Simulate the conversation by inserting AI responses"""
        if ai_insertion_points is None:
            # Default: AI responds after every user message
            ai_insertion_points = [i for i, msg in enumerate(conversation) if msg.get('role') == 'user']
        
        augmented_conversation = []
        self.conversation_history = []
        
        for i, message in enumerate(conversation):
            # Add the original message
            augmented_conversation.append(message)
            self.conversation_history.append(message)
            
            # Check if AI should respond after this message
            if i in ai_insertion_points:
                ai_response = self._generate_ai_response(message)
                if ai_response:
                    # Create AI response message
                    ai_message = {
                        'timestamp': message['timestamp'] + 0.001,
                        'user_id': 'assistant',
                        'user_name': 'AI Assistant',
                        'content': ai_response,
                        'role': 'assistant',
                        'is_ai_response': True
                    }
                    
                    augmented_conversation.append(ai_message)
                    self.conversation_history.append(ai_message)
                    self.ai_responses.append(ai_message)
                    
                    logger.info(f"AI responded after message {i}: {ai_response[:50]}...")
        
        return augmented_conversation
    
    def _generate_ai_response(self, message: Dict) -> Optional[str]:
        """Generate an AI response"""
        try:
            # Build context
            context = self._build_context(message)
            
            # Decide whether to respond
            should_respond = self.action_manager.should_respond(context)
            
            if should_respond:
                response = self.response_generator.generate_response(context, message)
                return response
            else:
                logger.info("AI decided not to respond to this message")
                return None
                
        except Exception as e:
            logger.error(f"Error generating AI response: {str(e)}")
            return None
    
    def _build_context(self, current_message: Dict) -> List[Dict]:
        """Build conversation context"""
        context = []
        
        # Add conversation history (excluding the current message)
        for msg in self.conversation_history[:-1]:
            context.append({
                'role': msg['role'],
                'content': msg['content'],
                'user_id': msg['user_id'],
                'name': msg.get('user_name', 'Unknown'),  # Include EID information
                'timestamp': msg['timestamp']
            })
        
        return context
    
    def save_simulation_results(self, output_path: str, conversation: List[Dict]) -> None:
        """Save simulation results to CSV"""
        try:
            with open(output_path, 'w', newline='', encoding='utf-8') as file:
                fieldnames = ['timestamp', 'user_id', 'user_name', 'content', 'role', 'is_ai_response']
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                
                writer.writeheader()
                for message in conversation:
                    row = {
                        'timestamp': message.get('timestamp', ''),
                        'user_id': message.get('user_id', ''),
                        'user_name': message.get('user_name', ''),
                        'content': message.get('content', ''),
                        'role': message.get('role', ''),
                        'is_ai_response': message.get('is_ai_response', False)
                    }
                    writer.writerow(row)
            
            logger.info(f"Simulation results saved to {output_path}")
            
        except Exception as e:
            logger.error(f"Error saving simulation results: {str(e)}")
    
    def get_simulation_stats(self) -> Dict:
        """Get simulation statistics"""
        return {
            'total_messages': len(self.conversation_history),
            'original_messages': len(self.conversation_history) - len(self.ai_responses),
            'ai_responses': len(self.ai_responses),
            'ai_response_rate': len(self.ai_responses) / max(1, len(self.conversation_history) - len(self.ai_responses)),
            'conversation_duration': self.conversation_history[-1]['timestamp'] - self.conversation_history[0]['timestamp'] if self.conversation_history else 0
        }

def main():
    """Run the demo simulation"""
    logger.info("=== Demo Simulation Pipeline ===")
    
    # Create sample conversation if it doesn't exist
    sample_file = Path(__file__).parent / "sample_conversation.csv"
    if not sample_file.exists():
        logger.error(f"Sample conversation file not found: {sample_file}")
        logger.info("Please run the main simulation script first to create sample data.")
        return False
    
    try:
        # Test 1: Default personality
        logger.info("\n--- Test 1: Default Personality ---")
        pipeline = DemoSimulationPipeline()
        
        conversation = pipeline.load_conversation_from_csv(str(sample_file))
        augmented_conversation = pipeline.simulate_conversation(conversation)
        
        stats = pipeline.get_simulation_stats()
        logger.info(f"Results: {stats['ai_responses']} AI responses out of {stats['total_messages']} total messages")
        
        # Save results
        output_dir = Path(__file__).parent / "demo_output"
        output_dir.mkdir(exist_ok=True)
        
        output_csv = output_dir / "demo_results.csv"
        pipeline.save_simulation_results(str(output_csv), augmented_conversation)
        
        # Test 2: Custom personality
        logger.info("\n--- Test 2: Analytical Personality ---")
        analytical_personality = MockPersonality(
            name="Analytical Leader",
            traits={
                'assertiveness': 0.8,
                'empathy': 0.4,
                'analytical': 0.9
            }
        )
        
        pipeline2 = DemoSimulationPipeline(
            personality=analytical_personality,
            task="You are an analytical project leader."
        )
        
        conversation2 = pipeline2.load_conversation_from_csv(str(sample_file))
        augmented_conversation2 = pipeline2.simulate_conversation(conversation2)
        
        stats2 = pipeline2.get_simulation_stats()
        logger.info(f"Results: {stats2['ai_responses']} AI responses out of {stats2['total_messages']} total messages")
        
        output_csv2 = output_dir / "analytical_results.csv"
        pipeline2.save_simulation_results(str(output_csv2), augmented_conversation2)
        
        # Test 3: Selective responses
        logger.info("\n--- Test 3: Selective Responses ---")
        pipeline3 = DemoSimulationPipeline()
        
        conversation3 = pipeline3.load_conversation_from_csv(str(sample_file))
        # AI responds only after messages 1, 3, 5
        augmented_conversation3 = pipeline3.simulate_conversation(conversation3, ai_insertion_points=[1, 3, 5])
        
        stats3 = pipeline3.get_simulation_stats()
        logger.info(f"Results: {stats3['ai_responses']} AI responses out of {stats3['total_messages']} total messages")
        
        output_csv3 = output_dir / "selective_results.csv"
        pipeline3.save_simulation_results(str(output_csv3), augmented_conversation3)
        
        # Print example responses
        logger.info("\n--- Example AI Responses ---")
        for i, response in enumerate(pipeline.ai_responses[:3]):
            logger.info(f"Response {i+1}: {response['content']}")
        
        logger.info(f"\nAll demo results saved to {output_dir}")
        logger.info("Demo completed successfully! ✅")
        
        return True
        
    except Exception as e:
        logger.error(f"Error in demo: {str(e)}", exc_info=True)
        return False

if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
