#!/usr/bin/env python3
"""
Script to consolidate all memory data from existing results into a single CSV file.
This script processes all the individual memory JSON files and combines them into one comprehensive dataset.
"""

import os
import logging
import pandas as pd
import json
import csv
from pathlib import Path
import glob

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def find_memory_json_files(base_dir="output_v2"):
    """Find all memory JSON files in the output directory structure"""
    
    # Look for memory JSON files in the output directory
    pattern = os.path.join(base_dir, "**", "*_memories.json")
    json_files = glob.glob(pattern, recursive=True)
    
    # Filter to only include personality_comparison_multi results
    multi_files = [f for f in json_files if 'personality_comparison_multi' in f]
    
    logger.info(f"Found {len(json_files)} total memory JSON files")
    logger.info(f"Filtered to {len(multi_files)} multi-conversation memory JSON files")
    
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
        # Format: room_1072_high_agreeableness_memories.json
        parts = filename.split('_')
        if len(parts) >= 2:
            run_info['conversation_id'] = parts[1]  # 1072
    else:
        # Fallback: extract from path parts
        for part in path_parts:
            if part.startswith('room_'):
                run_info['conversation_id'] = part.split('_')[1]  # Extract room number
                break
    
    # Create proper run_id format: YYYYMMDD_HHMMSS_ROOMID
    if 'run_timestamp' in run_info and 'room_id' in run_info:
        run_info['run_id'] = f"{run_info['run_timestamp']}_{run_info['room_id']}"
    
    return run_info

def process_memory_json(file_path):
    """Process a single memory JSON file and add metadata"""
    
    try:
        # Read the JSON file
        with open(file_path, 'r') as f:
            memories = json.load(f)
        
        # Extract run information from path
        run_info = extract_run_info_from_path(file_path)
        
        # Convert memories to DataFrame
        if not memories:
            logger.warning(f"No memories found in {file_path}")
            return None
        
        df = pd.DataFrame(memories)
        
        # Add metadata columns
        df['run_timestamp'] = run_info.get('run_timestamp', 'unknown')
        df['conversation_id'] = run_info.get('conversation_id', 'unknown')
        df['personality'] = run_info.get('personality', 'unknown')
        df['source_file'] = file_path
        
        # Create a unique run_id combining timestamp and room
        df['run_id'] = f"{run_info.get('run_timestamp', 'unknown')}_{run_info.get('room_id', 'unknown')}"
        
        logger.info(f"Processed {len(df)} memories from {file_path}")
        logger.info(f"  - Run: {df['run_id'].iloc[0]}")
        logger.info(f"  - Conversation: {df['conversation_id'].iloc[0]}")
        logger.info(f"  - Personality: {df['personality'].iloc[0]}")
        
        return df
        
    except Exception as e:
        logger.error(f"Error processing {file_path}: {e}")
        return None

def consolidate_memories(base_dir="output_v2", output_file="consolidated_memories.csv"):
    """Consolidate all memories into a single CSV file"""
    
    logger.info("=== CONSOLIDATING MEMORIES ===")
    
    # Find all memory JSON files
    json_files = find_memory_json_files(base_dir)
    
    if not json_files:
        logger.warning("No memory JSON files found")
        return None
    
    # Process each file
    all_dataframes = []
    
    for file_path in json_files:
        logger.info(f"Processing: {file_path}")
        df = process_memory_json(file_path)
        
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
    
    # Save consolidated CSV with proper quoting
    output_path = os.path.join(base_dir, output_file)
    consolidated_df.to_csv(output_path, index=False, quoting=csv.QUOTE_ALL, escapechar='\\')
    
    logger.info(f"Consolidated memories CSV saved to: {output_path}")
    logger.info(f"Total memories: {len(consolidated_df)}")
    logger.info(f"Total runs: {consolidated_df['run_id'].nunique()}")
    logger.info(f"Total conversations: {consolidated_df['conversation_id'].nunique()}")
    logger.info(f"Total personalities: {consolidated_df['personality'].nunique()}")
    
    # Print summary statistics
    logger.info("\n=== CONSOLIDATION SUMMARY ===")
    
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
    
    # Summary by conversation
    conversation_summary = consolidated_df.groupby('conversation_id').agg({
        'timestamp': 'count',
        'run_id': 'nunique'
    }).rename(columns={
        'timestamp': 'total_memories',
        'run_id': 'runs'
    })
    
    logger.info("\nSummary by conversation:")
    for conversation_id, stats in conversation_summary.iterrows():
        logger.info(f"  Room {conversation_id}: {stats['total_memories']} memories, {stats['runs']} runs")
    
    # Show sample data
    logger.info("\nSample data (first 3 memories):")
    sample_columns = ['timestamp', 'personality_context', 'summary', 'run_id', 'conversation_id']
    available_columns = [col for col in sample_columns if col in consolidated_df.columns]
    logger.info(consolidated_df[available_columns].head(3).to_string(index=False))
    
    return consolidated_df

def main():
    """Main function to consolidate memories"""
    
    # Configuration
    base_dir = "output_v2"
    output_file = "consolidated_memories.csv"
    
    # Check if base directory exists
    if not os.path.exists(base_dir):
        logger.error(f"Base directory not found: {base_dir}")
        return
    
    # Consolidate all memories
    consolidated_df = consolidate_memories(base_dir, output_file)
    
    if consolidated_df is not None:
        logger.info(f"\nConsolidation completed successfully!")
        logger.info(f"Output file: {os.path.join(base_dir, output_file)}")
        logger.info(f"Total memories: {len(consolidated_df)}")
        logger.info(f"Columns: {list(consolidated_df.columns)}")
    else:
        logger.error("Consolidation failed")

if __name__ == "__main__":
    main()
