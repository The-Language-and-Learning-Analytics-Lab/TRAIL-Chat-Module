#!/usr/bin/env python3
"""
Example script to run simulations on W3 chat data.
This script demonstrates how to load, group, and simulate conversations from the W3 dataset.

New Features:
- Configurable base prompt for response generation
- Disabled caching for consistent simulation results
- Optimized for batch processing without typing delays
"""

import os
import logging
from pathlib import Path
from simulation_pipeline_v2 import (
    SimulationConfig, 
    load_w3_data_from_csv, 
    simulate_multiple_conversations,
    save_batch_simulation_results
)

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """Main function to run W3 data simulation"""
    
    # Configuration
    csv_path = "data/W3ChatData.csv"
    output_dir = "output_v2/w3_simulation_results"
    max_conversations = 10  # Limit for testing - remove or increase for full run
    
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
        chatgpt_model="gpt-4o-mini",  # Updated to use faster model
        simulation_db_name="w3_simulation.db",
        cache_dir="simulation/cache",
        output_dir=output_dir,
        task="You are participating in a collaborative discussion. Help the team work together effectively.",
        conversation_id="w3_batch",  # Will be overridden per conversation
        # New configurable features:
        base_prompt=custom_prompt,  # Use custom prompt if provided, otherwise default
        action_manager_prompt=action_manager_prompt,  # Use custom action manager prompt if provided
        disable_cache=True  # Disable caching for more consistent simulation results
    )
    
    # Log configuration details
    logger.info("Simulation Configuration:")
    logger.info(f"  Model: {config.chatgpt_model}")
    logger.info(f"  Cache disabled: {config.disable_cache}")
    logger.info(f"  Custom base prompt: {'Yes' if config.base_prompt else 'No (using default)'}")
    if config.base_prompt:
        logger.info(f"  Base prompt preview: {config.base_prompt[:100]}...")
    
    logger.info("Loading W3 data from CSV...")
    
    # Load and group conversations by chat_room_id
    conversations = load_w3_data_from_csv(csv_path)
    
    if not conversations:
        logger.error("No conversations loaded from CSV")
        return
    
    logger.info(f"Loaded {len(conversations)} conversations")
    
    # Show some statistics about the data
    total_messages = sum(len(msgs) for msgs in conversations.values())
    logger.info(f"Total messages across all conversations: {total_messages}")
    
    # Show conversation sizes
    conversation_sizes = [(room_id, len(msgs)) for room_id, msgs in conversations.items()]
    conversation_sizes.sort(key=lambda x: x[1], reverse=True)
    
    logger.info("Top 10 conversations by message count:")
    for room_id, msg_count in conversation_sizes[:10]:
        logger.info(f"  Room {room_id}: {msg_count} messages")
    
    # Run simulations
    logger.info("Starting conversation simulations...")
    
    results = simulate_multiple_conversations(
        conversations=conversations,
        config=config,
        ai_insertion_points=None,  # Let AI decide when to respond
        max_conversations=max_conversations
    )
    
    # Save results
    logger.info("Saving simulation results...")
    save_batch_simulation_results(results, output_dir)
    
    # Print summary
    successful = len([r for r in results.values() if 'error' not in r])
    failed = len([r for r in results.values() if 'error' in r])
    
    logger.info(f"Simulation completed:")
    logger.info(f"  Successful: {successful}")
    logger.info(f"  Failed: {failed}")
    
    if successful > 0:
        total_ai_responses = sum(r.get('stats', {}).get('ai_responses', 0) for r in results.values() if 'error' not in r)
        logger.info(f"  Total AI responses generated: {total_ai_responses}")
    
    logger.info(f"Results saved to: {output_dir}")

if __name__ == "__main__":
    main()
