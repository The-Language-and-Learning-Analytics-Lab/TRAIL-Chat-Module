#!/usr/bin/env python3
"""
Test script to compare AI responses across different personality traits on multiple conversations.
This script tests N different conversations (configurable, default 10) with 5 different personality combinations each:
- high extraversion, medium others
- high agreeableness, medium others  
- high conscientiousness, medium others
- high neuroticism, medium others
- high openness, medium others

New Features:
- Tests multiple conversations (configurable number, default 10)
- Automatically selects conversations with the most messages
- Creates separate results for each conversation
- Generates a comprehensive CSV with all data including conversation_id and personality columns
- Configurable base prompt for response generation
- Disabled caching for consistent simulation results
- Optimized for batch processing without typing delays
"""

import os
import logging
import pandas as pd
import csv
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed
from dotenv import load_dotenv
from simulation_pipeline_v2 import (
    SimulationConfig, 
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

# Disable HTTP request logs from various libraries
logging.getLogger("httpx").setLevel(logging.WARNING)
logging.getLogger("urllib3").setLevel(logging.WARNING)
logging.getLogger("requests").setLevel(logging.WARNING)

def get_tested_room_ids(output_dir: str) -> set:
    """Get list of room IDs that have already been tested from room_results.json"""
    tested_rooms = set()
    
    # Check for room_results.json file
    results_json_path = os.path.join(output_dir, "room_results.json")
    if os.path.exists(results_json_path):
        try:
            import json
            with open(results_json_path, 'r') as f:
                data = json.load(f)
                tested_rooms = set(data.get('tested_rooms', []))
                logger.info(f"Found {len(tested_rooms)} already tested conversations in room_results.json")
        except Exception as e:
            logger.warning(f"Could not read room_results.json: {e}")
    
    return tested_rooms

def update_room_results(output_dir: str, room_id: int, room_details: dict):
    """Update the room_results.json file with new test results"""
    import json
    from datetime import datetime
    
    results_json_path = os.path.join(output_dir, "room_results.json")
    
    # Load existing data or create new
    if os.path.exists(results_json_path):
        try:
            with open(results_json_path, 'r') as f:
                data = json.load(f)
        except Exception as e:
            logger.warning(f"Could not read existing room_results.json: {e}")
            data = {"tested_rooms": [], "room_details": {}, "last_updated": ""}
    else:
        data = {"tested_rooms": [], "room_details": {}, "last_updated": ""}
    
    # Update data
    if room_id not in data["tested_rooms"]:
        data["tested_rooms"].append(room_id)
    
    data["room_details"][str(room_id)] = room_details
    data["last_updated"] = datetime.now().strftime("%Y-%m-%d")
    
    # Save updated data
    try:
        with open(results_json_path, 'w') as f:
            json.dump(data, f, indent=2)
        logger.info(f"Updated room_results.json with room {room_id}")
    except Exception as e:
        logger.error(f"Could not update room_results.json: {e}")

def save_individual_room_results(room_id: int, results: dict, output_dir: str):
    """Save results for a single room immediately after completion"""
    import json
    import pandas as pd
    from datetime import datetime
    
    # Create room-specific output directory
    room_output_dir = os.path.join(output_dir, f"room_{room_id}")
    os.makedirs(room_output_dir, exist_ok=True)
    
    # Save individual room results as JSON
    room_results_file = os.path.join(room_output_dir, f"room_{room_id}_results.json")
    try:
        with open(room_results_file, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        logger.info(f"Saved individual results to {room_results_file}")
    except Exception as e:
        logger.error(f"Could not save individual results: {e}")
    
    # Create a summary CSV for this room
    room_summary_data = []
    for personality_name, result in results.items():
        if 'error' not in result:
            stats = result.get('stats', {})
            room_summary_data.append({
                'conversation_id': room_id,
                'personality': personality_name,
                'ai_responses': stats.get('ai_responses', 0),
                'total_messages': stats.get('total_messages', 0),
                'ai_response_rate': stats.get('ai_response_rate', 0),
                'test_date': datetime.now().strftime("%Y-%m-%d")
            })
    
    if room_summary_data:
        room_summary_file = os.path.join(room_output_dir, f"room_{room_id}_summary.csv")
        try:
            df = pd.DataFrame(room_summary_data)
            df.to_csv(room_summary_file, index=False)
            logger.info(f"Saved room summary to {room_summary_file}")
        except Exception as e:
            logger.error(f"Could not save room summary: {e}")

def main(n_conversations=10):
    """Main function to run personality comparison test on multiple conversations"""
    
    # Load environment variables from .env file
    load_dotenv()
    
    # Configuration
    csv_path = "data/W3ChatData.csv"
    output_dir = "output_v2/personality_comparison_multi"
    
    # Speed optimization settings
    speed_mode = True  # Enable speed optimizations
    max_workers_per_room = 5  # Parallel personalities per room
    max_concurrent_rooms = 2  # Max rooms processing simultaneously (if implemented)
    
    # Optional: Customize base prompt for different experimental conditions
    custom_prompt = None  # Use default prompt
    
    # Optional: Customize action manager prompt for different decision-making behavior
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
    
    # Load the W3 data once for all conversations
    logger.info("=== LOADING W3 DATA ===")
    w3_data = load_w3_data_from_csv(csv_path)
    logger.info(f"Loaded W3 data with {len(w3_data)} conversations")
    
    # Select top N conversations by message count
    conversation_sizes = [(room_id, len(msgs)) for room_id, msgs in w3_data.items()]
    conversation_sizes.sort(key=lambda x: x[1], reverse=True)
    
    # Get top N conversations, but skip ones that have already been tested
    all_room_ids = [room_id for room_id, _ in conversation_sizes]
    tested_room_ids = get_tested_room_ids(output_dir)
    
    # Filter out already tested rooms
    available_room_ids = [room_id for room_id in all_room_ids if room_id not in tested_room_ids]
    
    # Select top N from available (untested) conversations
    test_room_ids = available_room_ids[:n_conversations]
    
    if tested_room_ids:
        logger.info(f"Found {len(tested_room_ids)} already tested conversations: {tested_room_ids}")
        for room_id in sorted(tested_room_ids):
            logger.info(f"  Room {room_id} - SKIPPED (results already in directory)")
        logger.info(f"Skipping tested conversations and selecting from {len(available_room_ids)} remaining")
    
    if not test_room_ids:
        logger.warning("No untested conversations available!")
        logger.info("All top conversations have already been tested.")
        logger.info("You can either:")
        logger.info("1. Increase the number of conversations to test more")
        logger.info("2. Delete existing results to re-run")
        logger.info("3. Use a different output directory")
        return
    
    logger.info(f"Selected top {len(test_room_ids)} untested conversations by message count:")
    for room_id in test_room_ids:
        msg_count = next((count for rid, count in conversation_sizes if rid == room_id), 0)
        logger.info(f"  Room {room_id}: {msg_count} messages")
    
    # Create output directory
    os.makedirs(output_dir, exist_ok=True)
    
    # Store all results for combined CSV generation
    all_results = {}
    
    # Test each conversation
    start_time = __import__('time').time()
    for i, room_id in enumerate(test_room_ids, 1):
        logger.info(f"\n=== TESTING CONVERSATION ROOM {room_id} ({i}/{len(test_room_ids)}) ===")
        room_start_time = __import__('time').time()
        
        # Create simulation configuration for this conversation
        config = SimulationConfig(
            openai_api_key=openai_api_key,
            chatgpt_model="gpt-4o-mini",  # Fast model for speed
            simulation_db_name=f"personality_test_room_{room_id}.db",
            cache_dir="simulation/cache",
            output_dir=f"{output_dir}/room_{room_id}",
            task="You are participating in a collaborative team discussion. Help the team work together effectively and contribute meaningfully to the conversation.",
            conversation_id=f"personality_comparison_room_{room_id}",
            base_prompt=custom_prompt,
            action_manager_prompt=action_manager_prompt,
            disable_cache=True  # Disable cache for consistent results
        )
        
        # Log configuration details (reduced)
        logger.info(f"Testing Room {room_id} ({len(w3_data[room_id])} messages) - Processing 5 personalities in parallel...")
        
        # Run personality test on this conversation with parallel processing
        results = run_personality_test_on_w3_conversation_parallel(
            csv_path=csv_path,
            room_id=room_id,
            config=config,
            ai_insertion_points=None,  # Let AI decide when to respond
            output_dir=config.output_dir,
            preloaded_data=w3_data,  # Pass the full data
            max_workers=5  # Process all 5 personalities in parallel
        )
        
        # Store results with room_id prefix
        all_results[room_id] = results
        
        # Print summary of results for this conversation (simplified)
        if results:
            total_ai_responses = 0
            personalities_tested = []
            successful_personalities = 0
            
            for personality_name, result in results.items():
                if 'error' not in result:
                    stats = result.get('stats', {})
                    ai_responses = stats.get('ai_responses', 0)
                    total_ai_responses += ai_responses
                    personalities_tested.append(personality_name)
                    successful_personalities += 1
                else:
                    logger.error(f"{personality_name}: ERROR - {result.get('error', 'Unknown error')}")
            
            # Single summary line instead of detailed breakdown
            logger.info(f"Room {room_id} completed: {successful_personalities}/5 personalities, {total_ai_responses} total AI responses")
            
            # Update room results tracking
            room_details = {
                "message_count": len(w3_data[room_id]),
                "personalities_tested": personalities_tested,
                "total_ai_responses": total_ai_responses,
                "test_date": __import__('datetime').datetime.now().strftime("%Y-%m-%d")
            }
            update_room_results(output_dir, room_id, room_details)
            
            # Save results immediately after each conversation
            logger.info(f"Saving results for room {room_id}...")
            save_individual_room_results(room_id, results, output_dir)
            
            # Log timing information
            room_duration = __import__('time').time() - room_start_time
            total_duration = __import__('time').time() - start_time
            avg_duration = total_duration / i
            remaining_time = avg_duration * (len(test_room_ids) - i)
            
            logger.info(f"Room {room_id} completed in {room_duration:.1f}s")
            logger.info(f"Total time: {total_duration:.1f}s | Avg per room: {avg_duration:.1f}s | Est. remaining: {remaining_time:.1f}s")
    
    # Generate combined CSV with all data (including previously saved results)
    logger.info("\n=== GENERATING COMBINED CSV ===")
    generate_combined_csv(all_results, output_dir)
    
    # Generate comprehensive summary CSV
    logger.info("\n=== GENERATING COMPREHENSIVE SUMMARY CSV ===")
    generate_comprehensive_summary_csv(all_results, output_dir)
    
    # Generate consolidated augmented conversations CSV
    logger.info("\n=== GENERATING CONSOLIDATED AUGMENTED CONVERSATIONS CSV ===")
    generate_consolidated_augmented_csv(output_dir)
    
    # Final summary
    logger.info(f"\n=== SIMULATION COMPLETED ===")
    logger.info(f"Tested {len(test_room_ids)} new conversations")
    logger.info(f"Total tested conversations: {len(get_tested_room_ids(output_dir))}")
    logger.info(f"Results saved to: {output_dir}")
    
    # Generate consolidated memories CSV
    logger.info("\n=== GENERATING CONSOLIDATED MEMORIES CSV ===")
    generate_consolidated_memories_csv(output_dir)
    
    logger.info(f"Multi-conversation personality comparison test completed. Results saved to: {output_dir}")

def generate_combined_csv(all_results, output_dir):
    """Generate a comprehensive CSV file with all conversation and personality data"""
    
    combined_data = []
    
    for room_id, room_results in all_results.items():
        for personality_name, result in room_results.items():
            if 'error' not in result:
                # Extract personality traits
                personality = result.get('personality', {})
                traits = personality.get('traits', {})
                
                # Extract statistics
                stats = result.get('stats', {})
                
                # Create row for this personality-conversation combination
                row = {
                    'conversation_id': room_id,
                    'personality': personality_name,
                    'extraversion': traits.get('extraversion', 'medium'),
                    'agreeableness': traits.get('agreeableness', 'medium'),
                    'conscientiousness': traits.get('conscientiousness', 'medium'),
                    'neuroticism': traits.get('neuroticism', 'medium'),
                    'openness': traits.get('openness', 'medium'),
                    'ai_responses': stats.get('ai_responses', 0),
                    'total_messages': stats.get('total_messages', 0),
                    'ai_response_rate': stats.get('ai_response_rate', 0.0),
                    'avg_response_length': stats.get('avg_response_length', 0.0),
                    'personality_description': personality.get('description', ''),
                    'output_directory': result.get('output_dir', ''),
                    'simulation_id': result.get('simulation_id', '')
                }
                
                combined_data.append(row)
    
    # Create DataFrame and save to CSV
    if combined_data:
        df = pd.DataFrame(combined_data)
        
        # Sort by conversation_id, then by personality
        df = df.sort_values(['conversation_id', 'personality'])
        
        # Save to CSV
        combined_csv_path = os.path.join(output_dir, 'combined_personality_comparison.csv')
        df.to_csv(combined_csv_path, index=False)
        
        logger.info(f"Combined CSV saved to: {combined_csv_path}")
        logger.info(f"Total rows: {len(df)}")
        logger.info(f"Conversations: {df['conversation_id'].nunique()}")
        logger.info(f"Personalities: {df['personality'].nunique()}")
        
        # Print summary statistics
        logger.info("\n=== SUMMARY STATISTICS ===")
        for room_id in df['conversation_id'].unique():
            room_data = df[df['conversation_id'] == room_id]
            logger.info(f"Room {room_id}:")
            logger.info(f"  - Total AI responses: {room_data['ai_responses'].sum()}")
            logger.info(f"  - Avg response rate: {room_data['ai_response_rate'].mean():.2%}")
            logger.info(f"  - Most active personality: {room_data.loc[room_data['ai_responses'].idxmax(), 'personality']}")
        
        # Show personality comparison across all conversations
        logger.info("\n=== PERSONALITY COMPARISON ACROSS ALL CONVERSATIONS ===")
        personality_summary = df.groupby('personality').agg({
            'ai_responses': 'sum',
            'ai_response_rate': 'mean',
            'avg_response_length': 'mean'
        }).round(3)
        
        for personality in personality_summary.index:
            row = personality_summary.loc[personality]
            logger.info(f"{personality}:")
            logger.info(f"  - Total AI responses: {row['ai_responses']}")
            logger.info(f"  - Avg response rate: {row['ai_response_rate']:.2%}")
            logger.info(f"  - Avg response length: {row['avg_response_length']:.1f} chars")
    
    else:
        logger.warning("No data to combine - all tests may have failed")

def generate_comprehensive_summary_csv(all_results, output_dir):
    """Generate a comprehensive summary CSV with aggregated statistics across all experiments"""
    
    summary_data = []
    
    # Overall experiment summary
    total_conversations = len(all_results)
    total_personalities = 5  # high_extraversion, high_agreeableness, high_conscientiousness, high_neuroticism, high_openness
    total_experiments = total_conversations * total_personalities
    
    # Aggregate statistics
    total_ai_responses = 0
    total_messages = 0
    all_response_rates = []
    all_response_lengths = []
    
    # Personality-level aggregations
    personality_stats = {}
    
    # Conversation-level aggregations
    conversation_stats = {}
    
    for room_id, room_results in all_results.items():
        conversation_ai_responses = 0
        conversation_messages = 0
        conversation_response_rates = []
        
        for personality_name, result in room_results.items():
            if 'error' not in result:
                stats = result.get('stats', {})
                ai_responses = stats.get('ai_responses', 0)
                total_messages_val = stats.get('total_messages', 0)
                response_rate = stats.get('ai_response_rate', 0.0)
                avg_length = stats.get('avg_response_length', 0.0)
                
                # Overall totals
                total_ai_responses += ai_responses
                total_messages += total_messages_val
                all_response_rates.append(response_rate)
                all_response_lengths.append(avg_length)
                
                # Conversation totals
                conversation_ai_responses += ai_responses
                conversation_messages = total_messages_val  # Should be same for all personalities in same conversation
                conversation_response_rates.append(response_rate)
                
                # Personality-level aggregation
                if personality_name not in personality_stats:
                    personality_stats[personality_name] = {
                        'total_responses': 0,
                        'response_rates': [],
                        'response_lengths': [],
                        'conversations': 0
                    }
                
                personality_stats[personality_name]['total_responses'] += ai_responses
                personality_stats[personality_name]['response_rates'].append(response_rate)
                personality_stats[personality_name]['response_lengths'].append(avg_length)
                personality_stats[personality_name]['conversations'] += 1
        
        # Store conversation-level stats
        conversation_stats[room_id] = {
            'total_responses': conversation_ai_responses,
            'total_messages': conversation_messages,
            'avg_response_rate': sum(conversation_response_rates) / len(conversation_response_rates) if conversation_response_rates else 0,
            'personalities_tested': len([r for r in room_results.values() if 'error' not in r])
        }
    
    # Calculate overall statistics
    overall_avg_response_rate = sum(all_response_rates) / len(all_response_rates) if all_response_rates else 0
    overall_avg_response_length = sum(all_response_lengths) / len(all_response_lengths) if all_response_lengths else 0
    
    # Create summary rows
    # 1. Overall experiment summary
    summary_data.append({
        'summary_type': 'overall_experiment',
        'metric_name': 'total_conversations',
        'metric_value': total_conversations,
        'description': 'Number of conversations tested'
    })
    
    summary_data.append({
        'summary_type': 'overall_experiment',
        'metric_name': 'total_personalities',
        'metric_value': total_personalities,
        'description': 'Number of personality types tested per conversation'
    })
    
    summary_data.append({
        'summary_type': 'overall_experiment',
        'metric_name': 'total_experiments',
        'metric_value': total_experiments,
        'description': 'Total number of personality-conversation combinations'
    })
    
    summary_data.append({
        'summary_type': 'overall_experiment',
        'metric_name': 'total_ai_responses',
        'metric_value': total_ai_responses,
        'description': 'Total AI responses across all experiments'
    })
    
    summary_data.append({
        'summary_type': 'overall_experiment',
        'metric_name': 'total_messages',
        'metric_value': total_messages,
        'description': 'Total messages across all conversations'
    })
    
    summary_data.append({
        'summary_type': 'overall_experiment',
        'metric_name': 'overall_avg_response_rate',
        'metric_value': overall_avg_response_rate,
        'description': 'Average response rate across all experiments'
    })
    
    summary_data.append({
        'summary_type': 'overall_experiment',
        'metric_name': 'overall_avg_response_length',
        'metric_value': overall_avg_response_length,
        'description': 'Average response length across all experiments'
    })
    
    # 2. Personality-level summaries
    for personality_name, stats in personality_stats.items():
        avg_response_rate = sum(stats['response_rates']) / len(stats['response_rates']) if stats['response_rates'] else 0
        avg_response_length = sum(stats['response_lengths']) / len(stats['response_lengths']) if stats['response_lengths'] else 0
        
        summary_data.append({
            'summary_type': 'personality_summary',
            'metric_name': f'{personality_name}_total_responses',
            'metric_value': stats['total_responses'],
            'description': f'Total AI responses for {personality_name}'
        })
        
        summary_data.append({
            'summary_type': 'personality_summary',
            'metric_name': f'{personality_name}_avg_response_rate',
            'metric_value': avg_response_rate,
            'description': f'Average response rate for {personality_name}'
        })
        
        summary_data.append({
            'summary_type': 'personality_summary',
            'metric_name': f'{personality_name}_avg_response_length',
            'metric_value': avg_response_length,
            'description': f'Average response length for {personality_name}'
        })
        
        summary_data.append({
            'summary_type': 'personality_summary',
            'metric_name': f'{personality_name}_conversations_tested',
            'metric_value': stats['conversations'],
            'description': f'Number of conversations tested for {personality_name}'
        })
    
    # 3. Conversation-level summaries
    for room_id, stats in conversation_stats.items():
        summary_data.append({
            'summary_type': 'conversation_summary',
            'metric_name': f'room_{room_id}_total_responses',
            'metric_value': stats['total_responses'],
            'description': f'Total AI responses in room {room_id}'
        })
        
        summary_data.append({
            'summary_type': 'conversation_summary',
            'metric_name': f'room_{room_id}_total_messages',
            'metric_value': stats['total_messages'],
            'description': f'Total messages in room {room_id}'
        })
        
        summary_data.append({
            'summary_type': 'conversation_summary',
            'metric_name': f'room_{room_id}_avg_response_rate',
            'metric_value': stats['avg_response_rate'],
            'description': f'Average response rate in room {room_id}'
        })
        
        summary_data.append({
            'summary_type': 'conversation_summary',
            'metric_name': f'room_{room_id}_personalities_tested',
            'metric_value': stats['personalities_tested'],
            'description': f'Number of personalities tested in room {room_id}'
        })
    
    # 4. Comparative analysis
    if personality_stats:
        # Find most/least active personalities
        most_active_personality = max(personality_stats.items(), key=lambda x: x[1]['total_responses'])
        least_active_personality = min(personality_stats.items(), key=lambda x: x[1]['total_responses'])
        
        summary_data.append({
            'summary_type': 'comparative_analysis',
            'metric_name': 'most_active_personality',
            'metric_value': most_active_personality[0],
            'description': f'Personality with most responses ({most_active_personality[1]["total_responses"]} total)'
        })
        
        summary_data.append({
            'summary_type': 'comparative_analysis',
            'metric_name': 'least_active_personality',
            'metric_value': least_active_personality[0],
            'description': f'Personality with least responses ({least_active_personality[1]["total_responses"]} total)'
        })
        
        # Find highest/lowest response rate personalities
        highest_rate_personality = max(personality_stats.items(), 
                                     key=lambda x: sum(x[1]['response_rates']) / len(x[1]['response_rates']) if x[1]['response_rates'] else 0)
        lowest_rate_personality = min(personality_stats.items(), 
                                    key=lambda x: sum(x[1]['response_rates']) / len(x[1]['response_rates']) if x[1]['response_rates'] else 0)
        
        highest_rate = sum(highest_rate_personality[1]['response_rates']) / len(highest_rate_personality[1]['response_rates']) if highest_rate_personality[1]['response_rates'] else 0
        lowest_rate = sum(lowest_rate_personality[1]['response_rates']) / len(lowest_rate_personality[1]['response_rates']) if lowest_rate_personality[1]['response_rates'] else 0
        
        summary_data.append({
            'summary_type': 'comparative_analysis',
            'metric_name': 'highest_response_rate_personality',
            'metric_value': highest_rate_personality[0],
            'description': f'Personality with highest response rate ({highest_rate:.2%})'
        })
        
        summary_data.append({
            'summary_type': 'comparative_analysis',
            'metric_name': 'lowest_response_rate_personality',
            'metric_value': lowest_rate_personality[0],
            'description': f'Personality with lowest response rate ({lowest_rate:.2%})'
        })
    
    # Create DataFrame and save to CSV
    if summary_data:
        df = pd.DataFrame(summary_data)
        
        # Save to CSV
        summary_csv_path = os.path.join(output_dir, 'comprehensive_experiment_summary.csv')
        df.to_csv(summary_csv_path, index=False)
        
        logger.info(f"Comprehensive summary CSV saved to: {summary_csv_path}")
        logger.info(f"Summary contains {len(df)} metrics across {df['summary_type'].nunique()} categories")
        
        # Print key summary statistics
        logger.info("\n=== COMPREHENSIVE EXPERIMENT SUMMARY ===")
        overall_metrics = df[df['summary_type'] == 'overall_experiment']
        for _, row in overall_metrics.iterrows():
            logger.info(f"{row['description']}: {row['metric_value']}")
        
        logger.info("\n=== PERSONALITY COMPARISON SUMMARY ===")
        personality_metrics = df[df['summary_type'] == 'personality_summary']
        for personality in ['high_extraversion', 'high_agreeableness', 'high_conscientiousness', 'high_neuroticism', 'high_openness']:
            personality_data = personality_metrics[personality_metrics['metric_name'].str.contains(personality)]
            if not personality_data.empty:
                total_responses = personality_data[personality_data['metric_name'].str.contains('total_responses')]['metric_value'].iloc[0]
                avg_rate = personality_data[personality_data['metric_name'].str.contains('avg_response_rate')]['metric_value'].iloc[0]
                logger.info(f"{personality}: {total_responses} responses, {avg_rate:.2%} avg rate")
        
        logger.info("\n=== CONVERSATION SUMMARY ===")
        conversation_metrics = df[df['summary_type'] == 'conversation_summary']
        for room_id in sorted([int(name.split('_')[1]) for name in conversation_metrics['metric_name'].unique() if 'room_' in name]):
            room_data = conversation_metrics[conversation_metrics['metric_name'].str.contains(f'room_{room_id}')]
            if not room_data.empty:
                total_responses = room_data[room_data['metric_name'].str.contains('total_responses')]['metric_value'].iloc[0]
                total_messages = room_data[room_data['metric_name'].str.contains('total_messages')]['metric_value'].iloc[0]
                avg_rate = room_data[room_data['metric_name'].str.contains('avg_response_rate')]['metric_value'].iloc[0]
                logger.info(f"Room {room_id}: {total_responses} AI responses, {total_messages} total messages, {avg_rate:.2%} avg rate")
        
        return df
    else:
        logger.warning("No data to summarize - all tests may have failed")
        return None

def generate_consolidated_augmented_csv(output_dir):
    """Generate a consolidated CSV with all augmented conversations from the current run"""
    
    import glob
    from pathlib import Path
    
    # Find all augmented CSV files in the current output directory
    pattern = os.path.join(output_dir, "**", "*_augmented.csv")
    csv_files = glob.glob(pattern, recursive=True)
    
    # Filter to only include personality_comparison_multi results
    csv_files = [f for f in csv_files if 'personality_comparison_multi' in f]
    
    if not csv_files:
        logger.warning("No augmented CSV files found in current run")
        return None
    
    logger.info(f"Found {len(csv_files)} augmented CSV files in current run")
    
    all_dataframes = []
    
    for file_path in csv_files:
        try:
            # Read the CSV file
            df = pd.read_csv(file_path)
            
            # Extract run information from path
            path_parts = Path(file_path).parts
            
            # Look for run timestamp pattern
            run_info = {}
            for part in path_parts:
                if part.startswith('run_') and '_room_' in part:
                    parts = part.split('_')
                    if len(parts) >= 4:
                        run_info['run_timestamp'] = f"{parts[1]}_{parts[2]}"
                        run_info['room_id'] = parts[4]
                        break
            
            # Extract personality from directory name
            for part in path_parts:
                if part.startswith('high_'):
                    run_info['personality'] = part
                    break
            
            # Extract conversation_id from filename
            filename = Path(file_path).name
            if '_room_' in filename:
                parts = filename.split('_')
                if len(parts) >= 2:
                    run_info['conversation_id'] = parts[1]
            
            # Add metadata columns
            df['run_timestamp'] = run_info.get('run_timestamp', 'unknown')
            df['conversation_id'] = run_info.get('conversation_id', 'unknown')
            df['personality'] = run_info.get('personality', 'unknown')
            df['source_file'] = file_path
            
            # Create a unique run_id
            df['run_id'] = f"{run_info.get('run_timestamp', 'unknown')}_{run_info.get('room_id', 'unknown')}"
            
            all_dataframes.append(df)
            
        except Exception as e:
            logger.error(f"Error processing {file_path}: {e}")
            continue
    
    if not all_dataframes:
        logger.warning("No dataframes were successfully processed")
        return None
    
    # Combine all dataframes
    consolidated_df = pd.concat(all_dataframes, ignore_index=True)
    
    # Sort by run_timestamp, then conversation_id, then timestamp
    consolidated_df = consolidated_df.sort_values(['run_timestamp', 'conversation_id', 'timestamp'])
    
    # Save consolidated CSV
    consolidated_csv_path = os.path.join(output_dir, 'consolidated_augmented_conversations.csv')
    consolidated_df.to_csv(consolidated_csv_path, index=False)
    
    logger.info(f"Consolidated augmented conversations CSV saved to: {consolidated_csv_path}")
    logger.info(f"Total rows: {len(consolidated_df)}")
    logger.info(f"Total runs: {consolidated_df['run_id'].nunique()}")
    logger.info(f"Total conversations: {consolidated_df['conversation_id'].nunique()}")
    logger.info(f"Total personalities: {consolidated_df['personality'].nunique()}")
    
    # Print summary statistics
    logger.info("\n=== CONSOLIDATION SUMMARY ===")
    
    # Summary by run
    run_summary = consolidated_df.groupby('run_id').agg({
        'conversation_id': 'nunique',
        'personality': 'nunique',
        'is_ai_response': 'sum',
        'timestamp': 'count'
    }).rename(columns={
        'conversation_id': 'conversations',
        'personality': 'personalities',
        'is_ai_response': 'ai_responses',
        'timestamp': 'total_messages'
    })
    
    logger.info("Summary by run:")
    for run_id, stats in run_summary.iterrows():
        logger.info(f"  {run_id}: {stats['conversations']} conversations, {stats['personalities']} personalities, {stats['ai_responses']} AI responses, {stats['total_messages']} total messages")
    
    # Summary by personality
    personality_summary = consolidated_df.groupby('personality').agg({
        'is_ai_response': 'sum',
        'timestamp': 'count',
        'run_id': 'nunique'
    }).rename(columns={
        'is_ai_response': 'ai_responses',
        'timestamp': 'total_messages',
        'run_id': 'runs'
    })
    
    logger.info("\nSummary by personality:")
    for personality, stats in personality_summary.iterrows():
        logger.info(f"  {personality}: {stats['ai_responses']} AI responses, {stats['total_messages']} total messages, {stats['runs']} runs")
    
    return consolidated_df

def generate_consolidated_memories_csv(output_dir):
    """Generate a consolidated CSV with all memories from the current run"""
    
    import glob
    import json
    from pathlib import Path
    
    # Find all memory JSON files in the current output directory
    pattern = os.path.join(output_dir, "**", "*_memories.json")
    json_files = glob.glob(pattern, recursive=True)
    
    # Filter to only include personality_comparison_multi results
    json_files = [f for f in json_files if 'personality_comparison_multi' in f]
    
    if not json_files:
        logger.warning("No memory JSON files found in current run")
        return None
    
    logger.info(f"Found {len(json_files)} memory JSON files in current run")
    
    all_dataframes = []
    
    for file_path in json_files:
        try:
            # Read the JSON file
            with open(file_path, 'r') as f:
                memories = json.load(f)
            
            if not memories:
                logger.warning(f"No memories found in {file_path}")
                continue
            
            # Convert memories to DataFrame
            df = pd.DataFrame(memories)
            
            # Extract run information from path
            path_parts = Path(file_path).parts
            
            # Look for run timestamp pattern
            run_info = {}
            for part in path_parts:
                if part.startswith('run_') and '_room_' in part:
                    parts = part.split('_')
                    if len(parts) >= 4:
                        run_info['run_timestamp'] = f"{parts[1]}_{parts[2]}"
                        run_info['room_id'] = parts[4]
                        break
            
            # Extract personality from directory name
            for part in path_parts:
                if part.startswith('high_'):
                    run_info['personality'] = part
                    break
            
            # Extract conversation_id from filename
            filename = Path(file_path).name
            if '_room_' in filename:
                parts = filename.split('_')
                if len(parts) >= 2:
                    run_info['conversation_id'] = parts[1]
            
            # Add metadata columns
            df['run_timestamp'] = run_info.get('run_timestamp', 'unknown')
            df['conversation_id'] = run_info.get('conversation_id', 'unknown')
            df['personality'] = run_info.get('personality', 'unknown')
            df['source_file'] = file_path
            
            # Create a unique run_id
            df['run_id'] = f"{run_info.get('run_timestamp', 'unknown')}_{run_info.get('room_id', 'unknown')}"
            
            all_dataframes.append(df)
            
        except Exception as e:
            logger.error(f"Error processing {file_path}: {e}")
            continue
    
    if not all_dataframes:
        logger.warning("No dataframes were successfully processed")
        return None
    
    # Combine all dataframes
    consolidated_df = pd.concat(all_dataframes, ignore_index=True)
    
    # Sort by run_timestamp, then conversation_id, then timestamp
    consolidated_df = consolidated_df.sort_values(['run_timestamp', 'conversation_id', 'timestamp'])
    
    # Save consolidated CSV with proper quoting
    consolidated_csv_path = os.path.join(output_dir, 'consolidated_memories.csv')
    consolidated_df.to_csv(consolidated_csv_path, index=False, quoting=csv.QUOTE_ALL, escapechar='\\')
    
    logger.info(f"Consolidated memories CSV saved to: {consolidated_csv_path}")
    logger.info(f"Total memories: {len(consolidated_df)}")
    logger.info(f"Total runs: {consolidated_df['run_id'].nunique()}")
    logger.info(f"Total conversations: {consolidated_df['conversation_id'].nunique()}")
    logger.info(f"Total personalities: {consolidated_df['personality'].nunique()}")
    
    # Print summary statistics
    logger.info("\n=== MEMORY CONSOLIDATION SUMMARY ===")
    
    # Summary by run
    run_summary = consolidated_df.groupby('run_id').agg({
        'conversation_id': 'nunique',
        'personality': 'nunique',
        'timestamp': 'count'
    }).rename(columns={
        'conversation_id': 'conversations',
        'personality': 'personalities',
        'timestamp': 'total_memories'
    })
    
    logger.info("Summary by run:")
    for run_id, stats in run_summary.iterrows():
        logger.info(f"  {run_id}: {stats['conversations']} conversations, {stats['personalities']} personalities, {stats['total_memories']} memories")
    
    # Summary by personality
    personality_summary = consolidated_df.groupby('personality').agg({
        'timestamp': 'count',
        'run_id': 'nunique'
    }).rename(columns={
        'timestamp': 'total_memories',
        'run_id': 'runs'
    })
    
    logger.info("\nSummary by personality:")
    for personality, stats in personality_summary.iterrows():
        logger.info(f"  {personality}: {stats['total_memories']} memories, {stats['runs']} runs")
    
    return consolidated_df

def run_experimental_comparison():
    """Example function showing how to run multiple experiments with different configurations"""
    logger.info("=== Experimental Multi-Conversation Comparison Example ===")
    
    # Load environment variables from .env file
    load_dotenv()
    
    # Load environment variables
    openai_api_key = os.environ.get('OPENAI_API_KEY')
    if not openai_api_key:
        logger.error("OPENAI_API_KEY environment variable not set")
        return
    
    csv_path = "data/W3ChatData.csv"
    test_room_ids = [1084, 1114, 1072]  # Different conversation sizes
    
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
        
        all_results = {}
        
        for room_id in test_room_ids:
            logger.info(f"Testing Room {room_id} with {exp_config['name']} configuration")
            
            # Create configuration for this experiment
            config = SimulationConfig(
                openai_api_key=openai_api_key,
                chatgpt_model="gpt-4o-mini",
                simulation_db_name=f"personality_test_{exp_config['name']}_room_{room_id}.db",
                cache_dir="simulation/cache",
                output_dir=f"output_v2/personality_comparison_{exp_config['name']}/room_{room_id}",
                task="You are participating in a collaborative team discussion. Help the team work together effectively and contribute meaningfully to the conversation.",
                conversation_id=f"personality_comparison_{exp_config['name']}_room_{room_id}",
                base_prompt=exp_config['base_prompt'],
                disable_cache=True
            )
            
            # Run the experiment
            results = run_personality_test_on_w3_conversation_parallel(
                csv_path=csv_path,
                room_id=room_id,
                config=config,
                ai_insertion_points=None,
                output_dir=config.output_dir
            )
            
            all_results[room_id] = results
        
        # Generate combined CSV for this experiment
        output_dir = f"output_v2/personality_comparison_{exp_config['name']}"
        generate_combined_csv(all_results, output_dir)
        
        # Generate comprehensive summary CSV for this experiment
        generate_comprehensive_summary_csv(all_results, output_dir)
        
        # Generate consolidated augmented conversations CSV for this experiment
        generate_consolidated_augmented_csv(output_dir)
        
        # Generate consolidated memories CSV for this experiment
        generate_consolidated_memories_csv(output_dir)
        
        # Log results summary
        total_responses = 0
        for room_results in all_results.values():
            if room_results:
                total_responses += sum(r.get('stats', {}).get('ai_responses', 0) for r in room_results.values() if 'error' not in r)
        
        logger.info(f"Experiment {exp_config['name']} completed: {total_responses} total AI responses across all conversations")

def show_available_conversations():
    """Show available conversations in the W3 data for testing"""
    # Load environment variables from .env file
    load_dotenv()
    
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
    
    logger.info("Top 20 conversations by message count:")
    for room_id, msg_count in conversation_sizes[:20]:
        logger.info(f"  Room {room_id}: {msg_count} messages")
    
    return conversation_sizes

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        if sys.argv[1] == "list":
            show_available_conversations()
        elif sys.argv[1] == "experiment":
            run_experimental_comparison()
        elif sys.argv[1].isdigit():
            # Allow specifying number of conversations as first argument
            n_conversations = int(sys.argv[1])
            main(n_conversations)
        elif sys.argv[1] == "fast":
            # Fast mode with optimizations
            n_conversations = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 5
            logger.info("🚀 FAST MODE ENABLED - Using speed optimizations")
            main(n_conversations)
        else:
            print("Usage:")
            print("  python test_personality_comparison_multi.py [N]        # Run with N conversations (default 10)")
            print("  python test_personality_comparison_multi.py fast [N]  # Fast mode with optimizations")
            print("  python test_personality_comparison_multi.py list     # Show available conversations")
            print("  python test_personality_comparison_multi.py experiment # Run experimental comparison")
            print("  python test_personality_comparison_multi.py 5        # Run with 5 conversations")
            print("  python test_personality_comparison_multi.py fast 3   # Fast mode with 3 conversations")
    else:
        main()
