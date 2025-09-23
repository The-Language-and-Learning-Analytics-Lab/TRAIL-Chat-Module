#!/usr/bin/env python3
"""
Test script for the full SimulationPipeline with real OpenAI API integration.

This script loads environment variables from .env file and tests the complete pipeline.
"""

import os
import sys
import logging
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add the current directory to Python path
sys.path.insert(0, str(Path(__file__).parent))

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_full_pipeline_with_real_api():
    """Test the full simulation pipeline with real OpenAI API"""
    logger.info("=== Testing Full Pipeline with Real OpenAI API ===")
    
    # Check if API key is available
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        logger.error("OPENAI_API_KEY not found in environment variables")
        logger.info("Please ensure your .env file contains the OPENAI_API_KEY")
        return False
    
    logger.info(f"Found OpenAI API key: {api_key[:10]}...")
    
    try:
        # Import the full app modules
        from app.models.web_config import WebBotConfig
        from app.services.personality import Personality, default_personality
        from simulation.simulation_pipeline import SimulationPipeline
        
        # Create configuration with real API key
        config = WebBotConfig(
            openai_api_key=api_key,
            chatgpt_model=os.getenv('CHATGPT_MODEL', 'gpt-4'),
            sqlite_db_name='full_pipeline_test.db'
        )
        
        logger.info(f"Using model: {config.chatgpt_model}")
        
        # Initialize pipeline with default personality
        pipeline = SimulationPipeline(
            config=config,
            personality=default_personality,
            task="You are participating in a team project planning discussion. Be helpful, collaborative, and provide thoughtful insights."
        )
        
        # Load sample conversation
        sample_file = Path(__file__).parent / "simulation" / "sample_conversation.csv"
        if not sample_file.exists():
            logger.error(f"Sample conversation file not found: {sample_file}")
            return False
        
        logger.info(f"Loading conversation from {sample_file}")
        conversation = pipeline.load_conversation_from_csv(str(sample_file))
        
        if not conversation:
            logger.error("Failed to load conversation")
            return False
        
        logger.info(f"Loaded {len(conversation)} messages")
        
        # Run simulation with selective responses (AI responds after messages 1, 3, 5)
        logger.info("Running simulation with selective AI responses...")
        ai_insertion_points = [1, 3, 5]  # AI responds after these message indices
        augmented_conversation = pipeline.simulate_conversation(
            conversation, 
            ai_insertion_points=ai_insertion_points
        )
        
        # Get statistics
        stats = pipeline.get_simulation_stats()
        logger.info(f"Simulation completed:")
        logger.info(f"  - Total messages: {stats['total_messages']}")
        logger.info(f"  - Original messages: {stats['original_messages']}")
        logger.info(f"  - AI responses: {stats['ai_responses']}")
        logger.info(f"  - AI response rate: {stats['ai_response_rate']:.2%}")
        logger.info(f"  - Conversation duration: {stats['conversation_duration']:.1f} seconds")
        
        # Save results
        output_dir = Path(__file__).parent / "simulation" / "full_pipeline_output"
        output_dir.mkdir(exist_ok=True)
        
        output_csv = output_dir / "full_pipeline_results.csv"
        output_summary = output_dir / "full_pipeline_summary.json"
        
        pipeline.save_simulation_results(str(output_csv), augmented_conversation)
        pipeline.save_simulation_summary(str(output_summary))
        
        logger.info(f"Results saved to {output_dir}")
        
        # Print AI responses
        if pipeline.ai_responses:
            logger.info("\n=== AI Responses ===")
            for i, response in enumerate(pipeline.ai_responses):
                logger.info(f"Response {i+1}: {response['content']}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error in full pipeline test: {str(e)}", exc_info=True)
        return False

def test_custom_personality_with_real_api():
    """Test with custom personality and real API"""
    logger.info("\n=== Testing Custom Personality with Real API ===")
    
    api_key = os.getenv('OPENAI_API_KEY')
    if not api_key:
        logger.error("OPENAI_API_KEY not found")
        return False
    
    try:
        from app.models.web_config import WebBotConfig
        from app.services.personality import Personality
        from simulation.simulation_pipeline import SimulationPipeline
        
        # Create analytical personality
        analytical_personality = Personality(
            name="Analytical Leader",
            traits={
                'assertiveness': 0.8,
                'empathy': 0.5,
                'analytical': 0.9,
                'adaptability': 0.6,
                'directness': 0.8,
                'verbosity': 0.7,
                'formality': 0.6,
                'question_frequency': 0.8,
                'agreement_tendency': 0.4,
                'initiative_taking': 0.9
            },
            description="A logical and systematic thinker who provides structured guidance"
        )
        
        # Create configuration
        config = WebBotConfig(
            openai_api_key=api_key,
            chatgpt_model=os.getenv('CHATGPT_MODEL', 'gpt-4'),
            sqlite_db_name='full_pipeline_test.db'
        )
        
        # Initialize pipeline
        pipeline = SimulationPipeline(
            config=config,
            personality=analytical_personality,
            task="You are an analytical project leader. Focus on systematic analysis, ask probing questions, and provide structured guidance."
        )
        
        # Load conversation
        sample_file = Path(__file__).parent / "simulation" / "sample_conversation.csv"
        conversation = pipeline.load_conversation_from_csv(str(sample_file))
        
        # Run simulation (AI responds to all user messages)
        augmented_conversation = pipeline.simulate_conversation(conversation)
        
        # Get statistics
        stats = pipeline.get_simulation_stats()
        logger.info(f"Analytical personality simulation completed:")
        logger.info(f"  - AI responses: {stats['ai_responses']}")
        logger.info(f"  - Personality: {analytical_personality.name}")
        
        # Save results
        output_dir = Path(__file__).parent / "simulation" / "full_pipeline_output"
        output_csv = output_dir / "analytical_personality_results.csv"
        pipeline.save_simulation_results(str(output_csv), augmented_conversation)
        
        # Print some AI responses
        if pipeline.ai_responses:
            logger.info("\n=== Analytical AI Responses ===")
            for i, response in enumerate(pipeline.ai_responses[:3]):  # Show first 3
                logger.info(f"Response {i+1}: {response['content']}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error in custom personality test: {str(e)}", exc_info=True)
        return False

def main():
    """Run all tests"""
    logger.info("Starting Full Pipeline Integration Tests...")
    
    # Check if .env file exists
    env_file = Path(__file__).parent / ".env"
    if not env_file.exists():
        logger.error(f".env file not found at {env_file}")
        logger.info("Please create a .env file with your OPENAI_API_KEY")
        return False
    
    logger.info(f"Found .env file at {env_file}")
    
    # Run tests
    tests = [
        test_full_pipeline_with_real_api,
        test_custom_personality_with_real_api
    ]
    
    results = []
    for test in tests:
        try:
            result = test()
            results.append(result)
        except Exception as e:
            logger.error(f"Test {test.__name__} failed with exception: {str(e)}")
            results.append(False)
    
    # Summary
    logger.info("\n=== Test Summary ===")
    passed = sum(results)
    total = len(results)
    logger.info(f"Tests passed: {passed}/{total}")
    
    if passed == total:
        logger.info("All full pipeline tests passed! ✅")
        logger.info("The simulation system is working with real OpenAI API integration!")
    else:
        logger.warning(f"{total - passed} tests failed ❌")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
