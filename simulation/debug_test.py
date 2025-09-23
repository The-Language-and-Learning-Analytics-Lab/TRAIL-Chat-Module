#!/usr/bin/env python3
"""
Debug test to check if confidence-based action manager is working
"""

import os
import sys
import logging
from dotenv import load_dotenv

# Add the project root to the path
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from simulation.services.action_manager import SimulationActionManager
from app.services.action_manager import ActionManager
from app.config import Config

# Set up logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def main():
    """Debug test to check action manager"""
    
    # Load environment variables
    load_dotenv()
    
    # Get API key
    openai_api_key = os.environ.get('OPENAI_API_KEY')
    if not openai_api_key:
        logger.error("OPENAI_API_KEY environment variable not set")
        return
    
    # Create config
    config = Config()
    config.openai_api_key = openai_api_key
    
    # Create action manager
    action_manager = ActionManager(config)
    
    # Create simulation action manager with confidence-based prompt
    sim_action_manager = SimulationActionManager(action_manager, "USE_COMPREHENSIVE_PROMPT")
    
    # Test with a simple context
    test_context = {
        'messages': [
            {'role': 'user', 'content': 'hi', 'name': 'test_user', 'timestamp': 1234567890}
        ]
    }
    
    logger.info("Testing action manager decision...")
    logger.info(f"Custom prompt: {sim_action_manager.custom_prompt}")
    logger.info(f"Client initialized: {sim_action_manager.client is not None}")
    
    # This should trigger the debug messages
    result = sim_action_manager.should_respond(test_context)
    
    logger.info(f"Decision result: {result}")
    logger.info(f"Decision reason: {sim_action_manager.last_decision_reason}")
    logger.info(f"Confidence score: {sim_action_manager.last_confidence_score}")

if __name__ == "__main__":
    main()
