#!/usr/bin/env python3
"""
Main script to run conversation simulations using the SimulationPipeline.

This script demonstrates how to:
1. Load conversation data from CSV
2. Configure AI personality and behavior
3. Run the simulation
4. Save results and generate reports
"""

import os
import sys
import logging
import argparse
from pathlib import Path
from typing import List, Optional

# Set up logging first
logger = logging.getLogger(__name__)

# Add the app directory to the path
app_path = str(Path(__file__).parent.parent / "app")
if app_path not in sys.path:
    sys.path.insert(0, app_path)

try:
    from simulation_pipeline import SimulationPipeline
    from models.web_config import WebBotConfig
    from services.personality import Personality, default_personality
except ImportError as e:
    logger.warning(f"Could not import app modules: {e}")
    logger.warning("Some features may not be available")
    
    # Mock classes for demo mode
    class WebBotConfig:
        def __init__(self, openai_api_key, chatgpt_model="gpt-4", sqlite_db_name="chat.db"):
            self.openai_api_key = openai_api_key
            self.chatgpt_model = chatgpt_model
            self.sqlite_db_name = sqlite_db_name
        
        @classmethod
        def from_env(cls, env_dict):
            return cls(
                openai_api_key=env_dict.get('OPENAI_API_KEY', ''),
                chatgpt_model=env_dict.get('OPEN_AI_MODEL', 'gpt-4'),
                sqlite_db_name=env_dict.get('SQLITE_DB_NAME', 'chat.db')
            )
    
    class Personality:
        def __init__(self, name, traits, description=""):
            self.name = name
            self.traits = traits
            self.description = description
    
    default_personality = Personality("Default", {})
    
    # Import the simulation pipeline which should handle its own imports
    from simulation_pipeline import SimulationPipeline

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_sample_conversation_csv(output_path: str) -> None:
    """
    Create a sample conversation CSV file for testing purposes.
    
    Args:
        output_path: Path where to save the sample CSV
    """
    import csv
    import time
    
    # Sample conversation data
    sample_data = [
        {
            'timestamp': time.time() - 300,  # 5 minutes ago
            'user_id': 'user1',
            'user_name': 'Alice',
            'content': 'Hi team! I wanted to discuss our project timeline.',
            'role': 'user'
        },
        {
            'timestamp': time.time() - 240,  # 4 minutes ago
            'user_id': 'user2',
            'user_name': 'Bob',
            'content': 'Great idea! I think we need to adjust the deadline.',
            'role': 'user'
        },
        {
            'timestamp': time.time() - 180,  # 3 minutes ago
            'user_id': 'user1',
            'user_name': 'Alice',
            'content': 'What challenges are you seeing with the current timeline?',
            'role': 'user'
        },
        {
            'timestamp': time.time() - 120,  # 2 minutes ago
            'user_id': 'user3',
            'user_name': 'Charlie',
            'content': 'I agree with Bob. The testing phase needs more time.',
            'role': 'user'
        },
        {
            'timestamp': time.time() - 60,  # 1 minute ago
            'user_id': 'user2',
            'user_name': 'Bob',
            'content': 'Exactly! We should probably add at least a week for testing.',
            'role': 'user'
        }
    ]
    
    try:
        with open(output_path, 'w', newline='', encoding='utf-8') as file:
            fieldnames = ['timestamp', 'user_id', 'user_name', 'content', 'role']
            writer = csv.DictWriter(file, fieldnames=fieldnames)
            
            writer.writeheader()
            for row in sample_data:
                writer.writerow(row)
        
        logger.info(f"Sample conversation CSV created at {output_path}")
        
    except Exception as e:
        logger.error(f"Error creating sample CSV: {str(e)}")

def load_personality_from_csv(csv_path: str) -> Personality:
    """
    Load personality configuration from a CSV file.
    
    Args:
        csv_path: Path to the personality CSV file
        
    Returns:
        Personality object configured with the CSV data
    """
    try:
        from services.personality import Personality
        
        # Load personality traits from CSV
        traits = {}
        with open(csv_path, 'r', encoding='utf-8') as file:
            import csv
            reader = csv.DictReader(file)
            
            for row in reader:
                trait_type = row.get('type', 'trait')
                name = row.get('name', '')
                value = float(row.get('value', 0.5))
                description = row.get('description', '')
                
                if trait_type == 'trait':
                    traits[name] = {
                        'value': value,
                        'description': description
                    }
        
        # Create personality object
        personality = Personality(
            name="Simulation Personality",
            traits=traits,
            description="Personality loaded from CSV for simulation"
        )
        
        logger.info(f"Loaded personality with {len(traits)} traits from {csv_path}")
        return personality
        
    except Exception as e:
        logger.error(f"Error loading personality from CSV: {str(e)}")
        logger.info("Using default personality instead")
        return default_personality

def run_simulation(
    input_csv: str,
    output_dir: str,
    personality_csv: Optional[str] = None,
    ai_insertion_points: Optional[List[int]] = None,
    task: Optional[str] = None
) -> None:
    """
    Run the conversation simulation.
    
    Args:
        input_csv: Path to input conversation CSV
        output_dir: Directory to save output files
        personality_csv: Optional path to personality CSV
        ai_insertion_points: Optional list of message indices where AI should respond
        task: Optional task description for the AI
    """
    try:
        # Create output directory if it doesn't exist
        Path(output_dir).mkdir(parents=True, exist_ok=True)
        
        # Load configuration
        config = WebBotConfig.from_env(os.environ)
        
        # Load personality if specified
        personality = None
        if personality_csv and os.path.exists(personality_csv):
            personality = load_personality_from_csv(personality_csv)
        
        # Initialize simulation pipeline
        pipeline = SimulationPipeline(
            config=config,
            personality=personality,
            task=task
        )
        
        logger.info("Simulation pipeline initialized")
        
        # Load conversation data
        logger.info(f"Loading conversation from {input_csv}")
        conversation = pipeline.load_conversation_from_csv(input_csv)
        
        if not conversation:
            logger.error("No conversation data loaded. Exiting.")
            return
        
        logger.info(f"Loaded {len(conversation)} messages")
        
        # Run simulation
        logger.info("Starting simulation...")
        augmented_conversation = pipeline.simulate_conversation(
            conversation=conversation,
            ai_insertion_points=ai_insertion_points
        )
        
        # Get simulation statistics
        stats = pipeline.get_simulation_stats()
        logger.info(f"Simulation completed:")
        logger.info(f"  - Total messages: {stats['total_messages']}")
        logger.info(f"  - Original messages: {stats['original_messages']}")
        logger.info(f"  - AI responses: {stats['ai_responses']}")
        logger.info(f"  - AI response rate: {stats['ai_response_rate']:.2%}")
        
        # Save results
        output_csv = Path(output_dir) / "simulation_results.csv"
        output_summary = Path(output_dir) / "simulation_summary.json"
        
        pipeline.save_simulation_results(str(output_csv), augmented_conversation)
        pipeline.save_simulation_summary(str(output_summary))
        
        logger.info(f"Results saved to {output_dir}")
        
        # Print some example AI responses
        if pipeline.ai_responses:
            logger.info("\nExample AI responses:")
            for i, response in enumerate(pipeline.ai_responses[:3]):  # Show first 3
                logger.info(f"  {i+1}. {response['content'][:100]}...")
        
    except Exception as e:
        logger.error(f"Error running simulation: {str(e)}", exc_info=True)

def main():
    """Main function to parse arguments and run simulation"""
    parser = argparse.ArgumentParser(description='Run conversation simulation')
    
    parser.add_argument(
        '--input', '-i',
        type=str,
        help='Input conversation CSV file path'
    )
    
    parser.add_argument(
        '--output', '-o',
        type=str,
        default='simulation_output',
        help='Output directory for results (default: simulation_output)'
    )
    
    parser.add_argument(
        '--personality', '-p',
        type=str,
        help='Optional personality CSV file path'
    )
    
    parser.add_argument(
        '--ai-points',
        type=str,
        help='Comma-separated list of message indices where AI should respond (e.g., "0,2,4")'
    )
    
    parser.add_argument(
        '--task',
        type=str,
        help='Task description for the AI'
    )
    
    parser.add_argument(
        '--create-sample',
        action='store_true',
        help='Create a sample conversation CSV file'
    )
    
    parser.add_argument(
        '--sample-output',
        type=str,
        default='sample_conversation.csv',
        help='Output path for sample CSV (default: sample_conversation.csv)'
    )
    
    args = parser.parse_args()
    
    # Handle sample creation
    if args.create_sample:
        create_sample_conversation_csv(args.sample_output)
        return
    
    # Check if input file is provided
    if not args.input:
        logger.error("Input CSV file is required. Use --input or -i to specify the file path.")
        logger.info("You can create a sample file using --create-sample")
        return
    
    # Parse AI insertion points if provided
    ai_insertion_points = None
    if args.ai_points:
        try:
            ai_insertion_points = [int(x.strip()) for x in args.ai_points.split(',')]
            logger.info(f"AI will respond after messages: {ai_insertion_points}")
        except ValueError:
            logger.error("Invalid AI insertion points format. Use comma-separated integers.")
            return
    
    # Run simulation
    run_simulation(
        input_csv=args.input,
        output_dir=args.output,
        personality_csv=args.personality,
        ai_insertion_points=ai_insertion_points,
        task=args.task
    )

if __name__ == "__main__":
    main()
