#!/usr/bin/env python3
"""
Test script for the new simulation pipeline v2 that mimics the web pipeline structure.
"""

import os
import sys
import logging
import time
import uuid
from pathlib import Path
from dotenv import load_dotenv

# Add the project root to the path
project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# Load environment variables
load_dotenv()

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def test_simulation_pipeline_v2():
    """Test the new simulation pipeline v2"""
    try:
        from simulation.simulation_pipeline_v2 import SimulationPipeline, SimulationConfig
        from simulation.simulation_database import SimulationDatabase
        from app.services.personality import Personality
        
        logger.info("=== Testing Simulation Pipeline V2 ===")
        
        # Check for OpenAI API key
        openai_api_key = os.getenv('OPENAI_API_KEY')
        if not openai_api_key:
            logger.error("OPENAI_API_KEY not found in environment variables")
            return False
        
        logger.info(f"Found OpenAI API key: {openai_api_key[:10]}...")
        
        # Create simulation configuration
        config = SimulationConfig(
            openai_api_key=openai_api_key,
            chatgpt_model="gpt-4",
            simulation_db_name="simulation_v2.db",
            cache_dir="simulation/cache",
            output_dir="simulation/output_v2",
            room_name="test_simulation_room",
            task="You are participating in a team conversation about project planning. Be helpful and collaborative.",
            personality=None  # Use default personality
        )
        
        # Initialize simulation database
        sim_db = SimulationDatabase("simulation/simulation_v2.db")
        
        # Create a unique run ID
        run_id = f"test_run_{int(time.time())}_{str(uuid.uuid4())[:8]}"
        
        # Create simulation run record
        sim_db.create_simulation_run(
            run_id=run_id,
            room_name=config.room_name,
            personality_name="Default",
            task_description=config.task
        )
        
        # Initialize simulation pipeline
        pipeline = SimulationPipeline(config)
        
        # Load sample conversation
        sample_csv_path = "simulation/sample_conversation.csv"
        if not os.path.exists(sample_csv_path):
            logger.error(f"Sample conversation file not found: {sample_csv_path}")
            return False
        
        conversation = pipeline.load_conversation_from_csv(sample_csv_path)
        if not conversation:
            logger.error("Failed to load conversation from CSV")
            return False
        
        logger.info(f"Loaded {len(conversation)} messages from CSV")
        
        # Run simulation
        logger.info("Starting simulation...")
        start_time = time.time()
        
        augmented_conversation = pipeline.simulate_conversation(conversation)
        
        end_time = time.time()
        simulation_duration = end_time - start_time
        
        # Get simulation statistics
        stats = pipeline.get_simulation_stats()
        
        logger.info("=== Simulation Results ===")
        logger.info(f"Total messages: {stats['total_messages']}")
        logger.info(f"Original messages: {stats['original_messages']}")
        logger.info(f"AI responses: {stats['ai_responses']}")
        logger.info(f"AI response rate: {stats['ai_response_rate']:.2%}")
        logger.info(f"Conversation duration: {stats['conversation_duration']:.1f} seconds")
        logger.info(f"Simulation processing time: {simulation_duration:.1f} seconds")
        logger.info(f"Personality: {stats['personality']}")
        logger.info(f"Room name: {stats['room_name']}")
        
        # Save results to database
        sim_db.update_simulation_run(
            run_id=run_id,
            end_time=end_time,
            total_messages=stats['total_messages'],
            ai_responses=stats['ai_responses'],
            ai_response_rate=stats['ai_response_rate'],
            conversation_duration=stats['conversation_duration'],
            status='completed'
        )
        
        # Save messages to database
        for i, message in enumerate(augmented_conversation):
            sim_db.add_simulation_message(
                run_id=run_id,
                message_index=i,
                timestamp=message['timestamp'],
                user_id=message['user_id'],
                user_name=message['user_name'],
                content=message['content'],
                role=message['role'],
                is_ai_response=message.get('is_ai_response', False)
            )
        
        # Save results to files
        os.makedirs(config.output_dir, exist_ok=True)
        
        results_file = f"{config.output_dir}/simulation_results_{run_id}.csv"
        summary_file = f"{config.output_dir}/simulation_summary_{run_id}.json"
        
        pipeline.save_simulation_results(results_file, augmented_conversation)
        pipeline.save_simulation_summary(summary_file)
        
        logger.info(f"Results saved to: {results_file}")
        logger.info(f"Summary saved to: {summary_file}")
        
        # Display AI responses
        if stats['ai_responses'] > 0:
            logger.info("=== AI Responses ===")
            for i, response in enumerate(pipeline.ai_responses, 1):
                logger.info(f"Response {i}: {response['content']}")
        
        # Test database queries
        logger.info("=== Testing Database Queries ===")
        
        # Get simulation run details
        run_details = sim_db.get_simulation_run(run_id)
        if run_details:
            logger.info(f"Retrieved run details: {run_details['run_id']}")
        
        # Get simulation messages
        messages = sim_db.get_simulation_messages(run_id)
        logger.info(f"Retrieved {len(messages)} messages from database")
        
        # List all simulation runs
        all_runs = sim_db.list_simulation_runs()
        logger.info(f"Total simulation runs in database: {len(all_runs)}")
        
        # Get database statistics
        db_stats = sim_db.get_database_stats()
        logger.info(f"Database statistics: {db_stats}")
        
        logger.info("=== Simulation Pipeline V2 Test Completed Successfully ===")
        return True
        
    except Exception as e:
        logger.error(f"Error in simulation pipeline v2 test: {str(e)}", exc_info=True)
        return False

def test_with_different_personalities():
    """Test simulation with different personalities"""
    try:
        from simulation.simulation_pipeline_v2 import SimulationPipeline, SimulationConfig
        from app.services.personality import Personality
        
        logger.info("=== Testing with Different Personalities ===")
        
        openai_api_key = os.getenv('OPENAI_API_KEY')
        if not openai_api_key:
            logger.error("OPENAI_API_KEY not found")
            return False
        
        # Test with analytical personality
        analytical_personality = Personality(
            name="Analytical Leader",
            traits={
                "communication_style": "direct and data-driven",
                "decision_making": "methodical and evidence-based",
                "collaboration": "structured and systematic"
            },
            description="An analytical leader who focuses on data and systematic approaches"
        )
        
        config = SimulationConfig(
            openai_api_key=openai_api_key,
            chatgpt_model="gpt-4",
            simulation_db_name="simulation_v2.db",
            cache_dir="simulation/cache",
            output_dir="simulation/output_v2",
            room_name="analytical_test_room",
            task="You are an analytical team member participating in project planning discussions.",
            personality=analytical_personality
        )
        
        pipeline = SimulationPipeline(config)
        
        # Load and run simulation
        conversation = pipeline.load_conversation_from_csv("simulation/sample_conversation.csv")
        if conversation:
            augmented_conversation = pipeline.simulate_conversation(conversation)
            stats = pipeline.get_simulation_stats()
            
            logger.info(f"Analytical personality results:")
            logger.info(f"  AI responses: {stats['ai_responses']}")
            logger.info(f"  Response rate: {stats['ai_response_rate']:.2%}")
            
            # Save results
            os.makedirs(config.output_dir, exist_ok=True)
            results_file = f"{config.output_dir}/analytical_personality_results.csv"
            pipeline.save_simulation_results(results_file, augmented_conversation)
            logger.info(f"Analytical results saved to: {results_file}")
        
        return True
        
    except Exception as e:
        logger.error(f"Error testing different personalities: {str(e)}", exc_info=True)
        return False

if __name__ == "__main__":
    logger.info("Starting Simulation Pipeline V2 Tests...")
    
    # Test basic functionality
    success1 = test_simulation_pipeline_v2()
    
    # Test with different personalities
    success2 = test_with_different_personalities()
    
    if success1 and success2:
        logger.info("All tests passed! ✅")
        sys.exit(0)
    else:
        logger.error("Some tests failed! ❌")
        sys.exit(1)
