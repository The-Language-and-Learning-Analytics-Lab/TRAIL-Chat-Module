#!/usr/bin/env python3
"""
Quick test to verify confidence-based action manager is working
"""

import os
import sys
import logging
from dotenv import load_dotenv

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulation.simulation_pipeline_v2 import (
    SimulationConfig, 
    run_personality_test_on_w3_conversation,
    load_w3_data_from_csv,
    convert_w3_to_simulation_format
)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """Quick test with limited messages"""
    
    # Load environment variables
    load_dotenv()
    
    # Configuration
    csv_path = "simulation/data/W3ChatData.csv"
    output_dir = "output_v2/quick_test"
    test_room_id = 953
    
    # Check if CSV file exists
    if not os.path.exists(csv_path):
        logger.error(f"CSV file not found: {csv_path}")
        return
    
    # Load environment variables for API key
    openai_api_key = os.environ.get('OPENAI_API_KEY')
    if not openai_api_key:
        logger.error("OPENAI_API_KEY environment variable not set")
        return
    
    # Create simulation configuration
    config = SimulationConfig(
        openai_api_key=openai_api_key,
        chatgpt_model="gpt-4o-mini",
        simulation_db_name="quick_test.db",
        cache_dir="simulation/cache",
        output_dir=output_dir,
        task="You are participating in a collaborative team discussion. Help the team work together effectively and contribute meaningfully to the conversation.",
        conversation_id="quick_test",
        action_manager_prompt="USE_COMPREHENSIVE_PROMPT",  # Use confidence-based system
        disable_cache=True
    )
    
    logger.info("Quick Test Configuration:")
    logger.info(f"  Model: {config.chatgpt_model}")
    logger.info(f"  Action manager: {config.action_manager_prompt}")
    
    # Load W3 data and limit to first 5 messages for quick testing
    logger.info("Loading W3 data...")
    w3_data = load_w3_data_from_csv(csv_path)
    
    if test_room_id not in w3_data:
        logger.error(f"Room {test_room_id} not found in data")
        return
    
    # Convert to simulation format first
    simulation_data = convert_w3_to_simulation_format(w3_data)
    
    # Find the test conversation and limit to first 5 messages
    test_conversation = None
    for conv in simulation_data:
        if conv['room_id'] == str(test_room_id):
            test_conversation = conv
            break
    
    if not test_conversation:
        logger.error(f"Could not find conversation for room {test_room_id}")
        return
    
    # Limit to first 5 messages for quick testing
    original_count = len(test_conversation['messages'])
    test_conversation['messages'] = test_conversation['messages'][:5]
    
    logger.info(f"Testing with {len(test_conversation['messages'])} messages (limited from {original_count})")
    
    # Run the test
    logger.info("Running quick personality test...")
    results = run_personality_test_on_w3_conversation(
        csv_path=None,  # We already have the data
        room_id=test_room_id,
        config=config,
        ai_insertion_points=None,
        output_dir=output_dir,
        simulation_data=simulation_data  # Pass the limited data
    )
    
    if results:
        logger.info("=== Quick Test Results ===")
        for personality, result in results.items():
            ai_responses = result.get('ai_responses', 0)
            total_messages = result.get('total_messages', 0)
            response_rate = (ai_responses / total_messages * 100) if total_messages > 0 else 0
            logger.info(f"{personality}: {ai_responses}/{total_messages} responses ({response_rate:.1f}%)")
    else:
        logger.error("No results returned")

if __name__ == "__main__":
    main()
