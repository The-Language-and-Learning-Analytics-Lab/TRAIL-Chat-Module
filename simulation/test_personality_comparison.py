#!/usr/bin/env python3
"""
Test script to compare AI responses across different personality traits.
This script tests a single conversation with 5 different personality combinations:
- high extraversion, medium others
- high agreeableness, medium others  
- high conscientiousness, medium others
- high neuroticism, medium others
- high openness, medium others

New Features:
- Configurable base prompt for response generation
- Disabled caching for consistent simulation results
- Optimized for batch processing without typing delays
"""

import os
import logging
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
from simulation_pipeline_v2 import (
    SimulationConfig, 
    run_personality_test_on_w3_conversation,
    run_personality_test_on_w3_conversation_parallel,
    load_w3_data_from_csv,
    convert_w3_to_simulation_format,
    test_single_conversation_with_personalities
)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """Main function to run personality comparison test"""
    
    # Load environment variables from .env file
    load_dotenv()
    
    # Configuration
    csv_path = "simulation/data/W3ChatData.csv"
    output_dir = "output_v2/personality_comparison"
    test_room_id = 953  # Example room ID from the data
    
    # Optional: Customize base prompt for different experimental conditions
    # Examples:
    # custom_prompt = "You are a helpful team member. Keep responses short and natural."
    # custom_prompt = "You are a collaborative teammate. Focus on task completion."
    # custom_prompt = "You are a supportive team member. Encourage others and ask questions."
    custom_prompt = None  # Use default prompt
    
    # Optional: Customize action manager prompt for different decision-making behavior
    # Examples:
    # action_manager_prompt = "You are deciding whether an AI should respond in a group chat. Respond with YES if the AI should engage, NO if it should wait."
    # action_manager_prompt = "Decide if the AI should respond: YES for engagement opportunities, NO to avoid interrupting."
    # action_manager_prompt = None  # Use default action manager behavior (comprehensive prompt)
    action_manager_prompt = "USE_COMPREHENSIVE_PROMPT"  # Use the new comprehensive decision-making prompt
    
    # Check if CSV file exists
    if not os.path.exists(csv_path):
        logger.error(f"CSV file not found: {csv_path}")
        return
    
    # Load environment variables for API key
    openai_api_key = os.environ.get('OPENAI_API_KEY')
    if not openai_api_key:
        logger.error("OPENAI_API_KEY environment variable not set")
        return
    
    # Create simulation configuration with new features
    config = SimulationConfig(
        openai_api_key=openai_api_key,
        chatgpt_model="gpt-4o-mini",
        simulation_db_name="personality_test.db",
        cache_dir="simulation/cache",
        output_dir=output_dir,
        task="You are participating in a collaborative team discussion. Help the team work together effectively and contribute meaningfully to the conversation.",
        conversation_id="personality_comparison",
        # New configurable features:
        base_prompt=custom_prompt,  # Use custom prompt if provided, otherwise default
        action_manager_prompt=action_manager_prompt,  # Use custom action manager prompt if provided
        disable_cache=True  # Disable caching for more consistent simulation results
    )
    
    # Log configuration details
    logger.info("Personality Comparison Test Configuration:")
    logger.info(f"  Model: {config.chatgpt_model}")
    logger.info(f"  Cache disabled: {config.disable_cache}")
    logger.info(f"  Custom base prompt: {'Yes' if config.base_prompt else 'No (using default)'}")
    if config.base_prompt:
        logger.info(f"  Base prompt preview: {config.base_prompt[:100]}...")
    logger.info(f"  Test room ID: {test_room_id}")
    logger.info(f"  Output directory: {output_dir}")
    
    logger.info("Starting personality comparison test...")
    
    # Option 1: Test a specific W3 conversation - FULL CONVERSATION
    logger.info(f"Testing W3 conversation room {test_room_id} - FULL CONVERSATION")
    
    # Load the conversation (no message limit - use full conversation)
    logger.info("=== LOADING FULL CONVERSATION ===")
    w3_data = load_w3_data_from_csv(csv_path)
    logger.info(f"Loaded W3 data with {len(w3_data)} conversations")
    
    if test_room_id in w3_data:
        message_count = len(w3_data[test_room_id])
        logger.info(f"Room {test_room_id} has {message_count} messages (using FULL conversation)")
        logger.info(f"First few messages: {[msg.get('content', 'NO_CONTENT')[:50] for msg in w3_data[test_room_id][:3]]}")
    else:
        logger.error(f"Room {test_room_id} not found in W3 data")
        return
    
    results = run_personality_test_on_w3_conversation_parallel(
        csv_path=csv_path,
        room_id=test_room_id,
        config=config,
        ai_insertion_points=None,  # Let AI decide when to respond
        output_dir=output_dir,
        preloaded_data=w3_data  # Pass the full data
    )
    
    # Print summary of results
    if results:
        logger.info("=== Personality Comparison Results ===")
        for personality_name, result in results.items():
            if 'error' not in result:
                stats = result.get('stats', {})
                logger.info(f"{personality_name}:")
                logger.info(f"  - AI responses: {stats.get('ai_responses', 0)}")
                logger.info(f"  - Response rate: {stats.get('ai_response_rate', 0):.2%}")
                logger.info(f"  - Personality: {result.get('personality', {})}")
            else:
                logger.error(f"{personality_name}: ERROR - {result.get('error', 'Unknown error')}")
    
    # Option 2: Test with a custom conversation (uncomment to use)
    # This example shows how to test with a custom conversation and different prompt styles
    # 
    # # Example 1: Task-focused conversation
    # custom_conversation = [
    #     {
    #         'timestamp': 1704067200.0,
    #         'user_id': 'user1',
    #         'user_name': 'Alice',
    #         'content': 'Hi team! I wanted to discuss our project timeline for the new feature launch.',
    #         'role': 'user'
    #     },
    #     {
    #         'timestamp': 1704067260.0,
    #         'user_id': 'user2', 
    #         'user_name': 'Bob',
    #         'content': 'Great idea! I think we need to adjust the deadline. The current timeline seems too aggressive.',
    #         'role': 'user'
    #     },
    #     {
    #         'timestamp': 1704067320.0,
    #         'user_id': 'user1',
    #         'user_name': 'Alice', 
    #         'content': 'What specific challenges are you seeing with the current timeline?',
    #         'role': 'user'
    #     }
    # ]
    # 
    # # Create a task-focused configuration
    # task_config = SimulationConfig(
    #     openai_api_key=openai_api_key,
    #     chatgpt_model="gpt-4o-mini",
    #     simulation_db_name="personality_test_task.db",
    #     cache_dir="simulation/cache",
    #     output_dir=output_dir,
    #     task="You are participating in a collaborative team discussion. Help the team work together effectively and contribute meaningfully to the conversation.",
    #     conversation_id="personality_comparison_task",
    #     base_prompt="You are a task-focused team member. Prioritize efficiency and goal achievement.",
    #     disable_cache=True
    # )
    # 
    # logger.info("Testing custom conversation with task-focused personality variations...")
    # custom_results = test_single_conversation_with_personalities(
    #     conversation=custom_conversation,
    #     config=task_config,
    #     ai_insertion_points=[0, 1, 2]  # AI responds after each message
    # )
    
    logger.info(f"Personality comparison test completed. Results saved to: {output_dir}")

def run_experimental_comparison():
    """Example function showing how to run multiple experiments with different configurations"""
    logger.info("=== Experimental Comparison Example ===")
    
    # Load environment variables
    openai_api_key = os.environ.get('OPENAI_API_KEY')
    if not openai_api_key:
        logger.error("OPENAI_API_KEY environment variable not set")
        return
    
    csv_path = "data/W3ChatData.csv"
    test_room_id = 953
    
    # Define different experimental conditions
    experimental_configs = [
        {
            "name": "default_prompt",
            "base_prompt": None,
            "description": "Using default base prompt"
        },
        {
            "name": "task_focused",
            "base_prompt": "You are a task-focused team member. Prioritize efficiency and goal achievement.",
            "description": "Task-focused base prompt"
        },
        {
            "name": "social_focused", 
            "base_prompt": "You are a social team member. Focus on building relationships and encouraging others.",
            "description": "Social-focused base prompt"
        }
    ]
    
    for exp_config in experimental_configs:
        logger.info(f"\n--- Running experiment: {exp_config['name']} ---")
        logger.info(f"Description: {exp_config['description']}")
        
        # Create configuration for this experiment
        config = SimulationConfig(
            openai_api_key=openai_api_key,
            chatgpt_model="gpt-4o-mini",
            simulation_db_name=f"personality_test_{exp_config['name']}.db",
            cache_dir="simulation/cache",
            output_dir=f"output_v2/personality_comparison_{exp_config['name']}",
            task="You are participating in a collaborative team discussion. Help the team work together effectively and contribute meaningfully to the conversation.",
            conversation_id=f"personality_comparison_{exp_config['name']}",
            base_prompt=exp_config['base_prompt'],
            disable_cache=True
        )
        
        # Run the experiment
        results = run_personality_test_on_w3_conversation(
            csv_path=csv_path,
            room_id=test_room_id,
            config=config,
            ai_insertion_points=None,
            output_dir=config.output_dir
        )
        
        # Log results summary
        if results:
            total_responses = sum(r.get('stats', {}).get('ai_responses', 0) for r in results.values() if 'error' not in r)
            logger.info(f"Experiment {exp_config['name']} completed: {total_responses} total AI responses")

def show_available_conversations():
    """Show available conversations in the W3 data for testing"""
    csv_path = "data/W3ChatData.csv"
    
    if not os.path.exists(csv_path):
        logger.error(f"CSV file not found: {csv_path}")
        return
    
    logger.info("Loading W3 data to show available conversations...")
    conversations = load_w3_data_from_csv(csv_path)
    
    if not conversations:
        logger.error("No conversations loaded")
        return
    
    logger.info(f"Found {len(conversations)} conversations:")
    
    # Show conversation sizes
    conversation_sizes = [(room_id, len(msgs)) for room_id, msgs in conversations.items()]
    conversation_sizes.sort(key=lambda x: x[1], reverse=True)
    
    logger.info("Top 10 conversations by message count:")
    for room_id, msg_count in conversation_sizes[:10]:
        logger.info(f"  Room {room_id}: {msg_count} messages")
    
    return conversation_sizes

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "list":
            show_available_conversations()
        elif sys.argv[1] == "experiment":
            run_experimental_comparison()
        else:
            print("Usage:")
            print("  python test_personality_comparison.py          # Run standard personality comparison")
            print("  python test_personality_comparison.py list     # Show available conversations")
            print("  python test_personality_comparison.py experiment # Run experimental comparison")
    else:
        main()
