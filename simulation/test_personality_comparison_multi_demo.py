#!/usr/bin/env python3
"""
Demo script to show the structure of the multi-conversation personality comparison test.
This script demonstrates the data structure and CSV generation without running actual simulations.
"""

import os
import logging
import pandas as pd
from pathlib import Path
from dotenv import load_dotenv
from simulation_pipeline_v2 import load_w3_data_from_csv

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_demo_results():
    """Create demo results to show the data structure"""
    
    # Load W3 data to get real conversation info
    csv_path = "simulation/data/W3ChatData.csv"
    w3_data = load_w3_data_from_csv(csv_path)
    
    # Select 3 conversations
    test_room_ids = [1084, 1114, 1072]  # 218, 173, 160 messages respectively
    
    # Create demo results structure
    demo_results = {}
    
    for room_id in test_room_ids:
        if room_id in w3_data:
            message_count = len(w3_data[room_id])
            
            # Create demo personality results
            personality_results = {}
            personalities = ['high_extraversion', 'high_agreeableness', 'high_conscientiousness', 'high_neuroticism', 'high_openness']
            
            for personality in personalities:
                # Create demo result data
                result = {
                    'personality': {
                        'name': personality,
                        'traits': {
                            'extraversion': 'high' if 'extraversion' in personality else 'medium',
                            'agreeableness': 'high' if 'agreeableness' in personality else 'medium',
                            'conscientiousness': 'high' if 'conscientiousness' in personality else 'medium',
                            'neuroticism': 'high' if 'neuroticism' in personality else 'medium',
                            'openness': 'high' if 'openness' in personality else 'medium'
                        },
                        'description': f'AI with high {personality.split("_")[1]} trait'
                    },
                    'stats': {
                        'ai_responses': 5 + (hash(f"{room_id}_{personality}") % 10),  # Demo: 5-14 responses
                        'total_messages': message_count,
                        'ai_response_rate': (5 + (hash(f"{room_id}_{personality}") % 10)) / message_count,
                        'avg_response_length': 50 + (hash(f"{room_id}_{personality}") % 100)  # Demo: 50-149 chars
                    },
                    'output_dir': f'output_v2/personality_comparison_multi/room_{room_id}/{personality}',
                    'simulation_id': f'sim_{room_id}_{personality}'
                }
                
                personality_results[personality] = result
            
            demo_results[room_id] = personality_results
    
    return demo_results

def generate_demo_combined_csv(all_results, output_dir):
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
        
        # Create output directory
        os.makedirs(output_dir, exist_ok=True)
        
        # Save to CSV
        combined_csv_path = os.path.join(output_dir, 'demo_combined_personality_comparison.csv')
        df.to_csv(combined_csv_path, index=False)
        
        logger.info(f"Demo combined CSV saved to: {combined_csv_path}")
        logger.info(f"Total rows: {len(df)}")
        logger.info(f"Conversations: {df['conversation_id'].nunique()}")
        logger.info(f"Personalities: {df['personality'].nunique()}")
        
        # Print summary statistics
        logger.info("\n=== DEMO SUMMARY STATISTICS ===")
        for room_id in df['conversation_id'].unique():
            room_data = df[df['conversation_id'] == room_id]
            logger.info(f"Room {room_id}:")
            logger.info(f"  - Total messages: {room_data['total_messages'].iloc[0]}")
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
        
        # Show first few rows of the CSV
        logger.info("\n=== SAMPLE DATA FROM COMBINED CSV ===")
        logger.info(df.head(10).to_string(index=False))
        
        return df
    else:
        logger.warning("No data to combine")
        return None

def generate_demo_comprehensive_summary_csv(all_results, output_dir):
    """Generate a comprehensive summary CSV file with aggregated statistics across all experiments (demo version)"""
    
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
    
    # Create summary rows (simplified version for demo)
    # 1. Overall experiment summary
    summary_data.append({
        'summary_type': 'overall_experiment',
        'metric_name': 'total_conversations',
        'metric_value': total_conversations,
        'description': 'Number of conversations tested'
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
        'metric_name': 'overall_avg_response_rate',
        'metric_value': overall_avg_response_rate,
        'description': 'Average response rate across all experiments'
    })
    
    # 2. Personality-level summaries (simplified)
    for personality_name, stats in personality_stats.items():
        avg_response_rate = sum(stats['response_rates']) / len(stats['response_rates']) if stats['response_rates'] else 0
        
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
    
    # 3. Comparative analysis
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
    
    # Create DataFrame and save to CSV
    if summary_data:
        df = pd.DataFrame(summary_data)
        
        # Save to CSV
        summary_csv_path = os.path.join(output_dir, 'demo_comprehensive_experiment_summary.csv')
        df.to_csv(summary_csv_path, index=False)
        
        logger.info(f"Demo comprehensive summary CSV saved to: {summary_csv_path}")
        logger.info(f"Summary contains {len(df)} metrics across {df['summary_type'].nunique()} categories")
        
        # Print key summary statistics
        logger.info("\n=== DEMO COMPREHENSIVE EXPERIMENT SUMMARY ===")
        overall_metrics = df[df['summary_type'] == 'overall_experiment']
        for _, row in overall_metrics.iterrows():
            logger.info(f"{row['description']}: {row['metric_value']}")
        
        logger.info("\n=== DEMO PERSONALITY COMPARISON SUMMARY ===")
        personality_metrics = df[df['summary_type'] == 'personality_summary']
        for personality in ['high_extraversion', 'high_agreeableness', 'high_conscientiousness', 'high_neuroticism', 'high_openness']:
            personality_data = personality_metrics[personality_metrics['metric_name'].str.contains(personality)]
            if not personality_data.empty:
                total_responses = personality_data[personality_data['metric_name'].str.contains('total_responses')]['metric_value'].iloc[0]
                avg_rate = personality_data[personality_data['metric_name'].str.contains('avg_response_rate')]['metric_value'].iloc[0]
                logger.info(f"{personality}: {total_responses} responses, {avg_rate:.2%} avg rate")
        
        return df
    else:
        logger.warning("No data to summarize")
        return None

def main():
    """Main function to demonstrate the multi-conversation personality comparison structure"""
    
    # Load environment variables from .env file
    load_dotenv()
    
    logger.info("=== DEMO: Multi-Conversation Personality Comparison ===")
    
    # Create demo results
    logger.info("Creating demo results...")
    demo_results = create_demo_results()
    
    # Generate combined CSV
    output_dir = "output_v2/personality_comparison_multi_demo"
    logger.info("Generating demo combined CSV...")
    df = generate_demo_combined_csv(demo_results, output_dir)
    
    # Generate comprehensive summary CSV
    logger.info("Generating demo comprehensive summary CSV...")
    summary_df = generate_demo_comprehensive_summary_csv(demo_results, output_dir)
    
    if df is not None:
        logger.info(f"\nDemo completed successfully!")
        logger.info(f"Generated CSV with {len(df)} rows covering:")
        logger.info(f"  - {df['conversation_id'].nunique()} conversations")
        logger.info(f"  - {df['personality'].nunique()} personality types")
        logger.info(f"  - {df['ai_responses'].sum()} total AI responses")
        
        # Show the structure of the data
        logger.info(f"\nCSV Structure:")
        logger.info(f"Columns: {list(df.columns)}")
        logger.info(f"Data types: {dict(df.dtypes)}")
    
    logger.info(f"\nTo run the actual simulation, use:")
    logger.info(f"python simulation/test_personality_comparison_multi.py")

if __name__ == "__main__":
    main()
