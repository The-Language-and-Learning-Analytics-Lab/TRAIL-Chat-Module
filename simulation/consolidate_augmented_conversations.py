#!/usr/bin/env python3
"""
Script to consolidate all augmented conversations from existing results into a single CSV file.
This script processes all the individual augmented CSV files and combines them into one comprehensive dataset.
"""

import os
import logging
import pandas as pd
from pathlib import Path
import glob

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def find_augmented_csv_files(base_dir="output_v2"):
    """Find all augmented CSV files in the output directory structure"""
    
    # Look for augmented CSV files in the output directory
    pattern = os.path.join(base_dir, "**", "*_augmented.csv")
    csv_files = glob.glob(pattern, recursive=True)
    
    # Filter to only include personality_comparison_multi results
    multi_files = [f for f in csv_files if 'personality_comparison_multi' in f]
    
    logger.info(f"Found {len(csv_files)} total augmented CSV files")
    logger.info(f"Filtered to {len(multi_files)} multi-conversation augmented CSV files")
    
    return multi_files

def extract_run_info_from_path(file_path):
    """Extract run information from the file path"""
    
    path_parts = Path(file_path).parts
    
    # Look for run timestamp pattern (e.g., run_20250917_180720_room_1072)
    run_info = {}
    
    for part in path_parts:
        if part.startswith('run_') and '_room_' in part:
            # Extract timestamp and room from run directory name
            # Format: run_YYYYMMDD_HHMMSS_room_ROOMID
            parts = part.split('_')
            if len(parts) >= 4:
                run_info['run_timestamp'] = f"{parts[1]}_{parts[2]}"  # YYYYMMDD_HHMMSS
                run_info['room_id'] = parts[4]  # ROOMID
                break
    
    # Extract personality from directory name
    for part in path_parts:
        if part.startswith('high_'):
            run_info['personality'] = part
            break
    
    # Extract conversation_id from filename
    filename = Path(file_path).name
    if '_room_' in filename:
        # Format: room_1072_high_agreeableness_augmented.csv
        parts = filename.split('_')
        if len(parts) >= 2:
            run_info['conversation_id'] = parts[1]  # 1072
    else:
        # Fallback: extract from path parts
        for part in path_parts:
            if part.startswith('room_'):
                run_info['conversation_id'] = part.split('_')[1]  # Extract room number
                break
    
    return run_info

def process_augmented_csv(file_path):
    """Process a single augmented CSV file and add metadata"""
    
    try:
        # Read the CSV file
        df = pd.read_csv(file_path)
        
        # Extract run information from path
        run_info = extract_run_info_from_path(file_path)
        
        # Add metadata columns
        df['run_timestamp'] = run_info.get('run_timestamp', 'unknown')
        df['conversation_id'] = run_info.get('conversation_id', 'unknown')
        df['personality'] = run_info.get('personality', 'unknown')
        df['source_file'] = file_path
        
        # Create a unique run_id combining timestamp and room
        df['run_id'] = f"{run_info.get('run_timestamp', 'unknown')}_{run_info.get('room_id', 'unknown')}"
        
        logger.info(f"Processed {len(df)} rows from {file_path}")
        logger.info(f"  - Run: {df['run_id'].iloc[0]}")
        logger.info(f"  - Conversation: {df['conversation_id'].iloc[0]}")
        logger.info(f"  - Personality: {df['personality'].iloc[0]}")
        
        return df
        
    except Exception as e:
        logger.error(f"Error processing {file_path}: {e}")
        return None

def consolidate_augmented_conversations(base_dir="output_v2", output_file="consolidated_augmented_conversations.csv"):
    """Consolidate all augmented conversations into a single CSV file"""
    
    logger.info("=== CONSOLIDATING AUGMENTED CONVERSATIONS ===")
    
    # Find all augmented CSV files
    csv_files = find_augmented_csv_files(base_dir)
    
    if not csv_files:
        logger.warning("No augmented CSV files found")
        return None
    
    # Process each file
    all_dataframes = []
    
    for file_path in csv_files:
        logger.info(f"Processing: {file_path}")
        df = process_augmented_csv(file_path)
        
        if df is not None:
            all_dataframes.append(df)
    
    if not all_dataframes:
        logger.error("No dataframes were successfully processed")
        return None
    
    # Combine all dataframes
    logger.info(f"Combining {len(all_dataframes)} dataframes...")
    consolidated_df = pd.concat(all_dataframes, ignore_index=True)
    
    # Sort by run_timestamp, then conversation_id, then timestamp
    consolidated_df = consolidated_df.sort_values(['run_timestamp', 'conversation_id', 'timestamp'])
    
    # Save consolidated CSV
    output_path = os.path.join(base_dir, output_file)
    consolidated_df.to_csv(output_path, index=False)
    
    logger.info(f"Consolidated CSV saved to: {output_path}")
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
    
    # Summary by conversation
    conversation_summary = consolidated_df.groupby('conversation_id').agg({
        'is_ai_response': 'sum',
        'timestamp': 'count',
        'run_id': 'nunique'
    }).rename(columns={
        'is_ai_response': 'ai_responses',
        'timestamp': 'total_messages',
        'run_id': 'runs'
    })
    
    logger.info("\nSummary by conversation:")
    for conversation_id, stats in conversation_summary.iterrows():
        logger.info(f"  Room {conversation_id}: {stats['ai_responses']} AI responses, {stats['total_messages']} total messages, {stats['runs']} runs")
    
    return consolidated_df

def main():
    """Main function to consolidate augmented conversations"""
    
    # Configuration
    base_dir = "output_v2"
    output_file = "consolidated_augmented_conversations.csv"
    
    # Check if base directory exists
    if not os.path.exists(base_dir):
        logger.error(f"Base directory not found: {base_dir}")
        return
    
    # Consolidate all augmented conversations
    consolidated_df = consolidate_augmented_conversations(base_dir, output_file)
    
    if consolidated_df is not None:
        logger.info(f"\nConsolidation completed successfully!")
        logger.info(f"Output file: {os.path.join(base_dir, output_file)}")
        logger.info(f"Total messages: {len(consolidated_df)}")
        logger.info(f"Columns: {list(consolidated_df.columns)}")
        
        # Show sample data
        logger.info("\nSample data (first 5 rows):")
        logger.info(consolidated_df.head().to_string(index=False))
    else:
        logger.error("Consolidation failed")

if __name__ == "__main__":
    main()
