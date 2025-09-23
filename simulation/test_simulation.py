#!/usr/bin/env python3
"""
Test script for the SimulationPipeline.

This script demonstrates how to:
1. Load a sample conversation
2. Run the simulation with different configurations
3. Save and analyze results
"""

import os
import sys
import logging
from pathlib import Path

# Add the app directory to the path
sys.path.append(str(Path(__file__).parent.parent / "app"))

from simulation_pipeline import SimulationPipeline
from models.web_config import WebBotConfig
from services.personality import Personality, default_personality

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_basic_simulation():
    """Test basic simulation functionality"""
    logger.info("=== Testing Basic Simulation ===")
    
    try:
        # Create a mock configuration
        config = WebBotConfig(
            openai_api_key=os.getenv('OPENAI_API_KEY', 'mock-key'),
            chatgpt_model='gpt-4',
            sqlite_db_name='test_simulation.db'
        )
        
        # Initialize pipeline with default personality
        pipeline = SimulationPipeline(
            config=config,
            personality=default_personality,
            task="You are participating in a team project planning discussion. Be helpful and collaborative."
        )
        
        # Load sample conversation
        sample_file = Path(__file__).parent / "sample_conversation.csv"
        if not sample_file.exists():
            logger.error(f"Sample conversation file not found: {sample_file}")
            return False
        
        logger.info(f"Loading conversation from {sample_file}")
        conversation = pipeline.load_conversation_from_csv(str(sample_file))
        
        if not conversation:
            logger.error("Failed to load conversation")
            return False
        
        logger.info(f"Loaded {len(conversation)} messages")
        
        # Run simulation
        logger.info("Running simulation...")
        augmented_conversation = pipeline.simulate_conversation(conversation)
        
        # Get statistics
        stats = pipeline.get_simulation_stats()
        logger.info(f"Simulation completed:")
        logger.info(f"  - Total messages: {stats['total_messages']}")
        logger.info(f"  - Original messages: {stats['original_messages']}")
        logger.info(f"  - AI responses: {stats['ai_responses']}")
        logger.info(f"  - AI response rate: {stats['ai_response_rate']:.2%}")
        
        # Save results
        output_dir = Path(__file__).parent / "test_output"
        output_dir.mkdir(exist_ok=True)
        
        output_csv = output_dir / "test_results.csv"
        output_summary = output_dir / "test_summary.json"
        
        pipeline.save_simulation_results(str(output_csv), augmented_conversation)
        pipeline.save_simulation_summary(str(output_summary))
        
        logger.info(f"Results saved to {output_dir}")
        
        # Print some example AI responses
        if pipeline.ai_responses:
            logger.info("\nExample AI responses:")
            for i, response in enumerate(pipeline.ai_responses[:3]):
                logger.info(f"  {i+1}. {response['content'][:100]}...")
        
        return True
        
    except Exception as e:
        logger.error(f"Error in basic simulation test: {str(e)}", exc_info=True)
        return False

def test_selective_responses():
    """Test simulation with selective AI responses"""
    logger.info("\n=== Testing Selective Responses ===")
    
    try:
        # Create configuration
        config = WebBotConfig(
            openai_api_key=os.getenv('OPENAI_API_KEY', 'mock-key'),
            chatgpt_model='gpt-4',
            sqlite_db_name='test_simulation.db'
        )
        
        # Initialize pipeline
        pipeline = SimulationPipeline(
            config=config,
            personality=default_personality,
            task="You are a project manager helping with timeline discussions."
        )
        
        # Load conversation
        sample_file = Path(__file__).parent / "sample_conversation.csv"
        conversation = pipeline.load_conversation_from_csv(str(sample_file))
        
        # Run simulation with selective responses (AI responds after messages 1, 3, 5)
        ai_insertion_points = [1, 3, 5]
        logger.info(f"AI will respond after messages: {ai_insertion_points}")
        
        augmented_conversation = pipeline.simulate_conversation(
            conversation, 
            ai_insertion_points=ai_insertion_points
        )
        
        # Get statistics
        stats = pipeline.get_simulation_stats()
        logger.info(f"Selective simulation completed:")
        logger.info(f"  - AI responses: {stats['ai_responses']}")
        logger.info(f"  - Expected responses: {len(ai_insertion_points)}")
        
        # Save results
        output_dir = Path(__file__).parent / "test_output"
        output_csv = output_dir / "selective_results.csv"
        pipeline.save_simulation_results(str(output_csv), augmented_conversation)
        
        return True
        
    except Exception as e:
        logger.error(f"Error in selective responses test: {str(e)}", exc_info=True)
        return False

def test_custom_personality():
    """Test simulation with custom personality"""
    logger.info("\n=== Testing Custom Personality ===")
    
    try:
        # Create custom personality
        custom_personality = Personality(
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
            openai_api_key=os.getenv('OPENAI_API_KEY', 'mock-key'),
            chatgpt_model='gpt-4',
            sqlite_db_name='test_simulation.db'
        )
        
        # Initialize pipeline with custom personality
        pipeline = SimulationPipeline(
            config=config,
            personality=custom_personality,
            task="You are an analytical project leader helping with strategic planning."
        )
        
        # Load conversation
        sample_file = Path(__file__).parent / "sample_conversation.csv"
        conversation = pipeline.load_conversation_from_csv(str(sample_file))
        
        # Run simulation
        augmented_conversation = pipeline.simulate_conversation(conversation)
        
        # Get statistics
        stats = pipeline.get_simulation_stats()
        logger.info(f"Custom personality simulation completed:")
        logger.info(f"  - AI responses: {stats['ai_responses']}")
        logger.info(f"  - Personality: {custom_personality.name}")
        
        # Save results
        output_dir = Path(__file__).parent / "test_output"
        output_csv = output_dir / "custom_personality_results.csv"
        pipeline.save_simulation_results(str(output_csv), augmented_conversation)
        
        return True
        
    except Exception as e:
        logger.error(f"Error in custom personality test: {str(e)}", exc_info=True)
        return False

def main():
    """Run all tests"""
    logger.info("Starting SimulationPipeline tests...")
    
    # Check if OpenAI API key is available
    if not os.getenv('OPENAI_API_KEY'):
        logger.warning("OPENAI_API_KEY not set. Tests will use mock configuration.")
        logger.warning("Set OPENAI_API_KEY environment variable for real AI responses.")
    
    # Run tests
    tests = [
        test_basic_simulation,
        test_selective_responses,
        test_custom_personality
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
        logger.info("All tests passed! ✅")
    else:
        logger.warning(f"{total - passed} tests failed ❌")
    
    return passed == total

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
