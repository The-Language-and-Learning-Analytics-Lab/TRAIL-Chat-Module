import socket
import os
from ..models.web_config import WebBotConfig
from ..pipelines.web_pipeline import WebPipeline
import logging

logger = logging.getLogger(__name__)

def create_pipeline():
    """Create a new pipeline instance"""
    try:
        config = WebBotConfig.from_env(os.environ)
        if not config.openai_api_key:
            raise ValueError("OpenAI API key is not set")
        
        # Create pipeline without room name initially
        pipeline = WebPipeline(config)
        logger.info("Successfully initialized pipeline")
        return pipeline
    except Exception as e:
        logger.error(f"Error initializing pipeline: {str(e)}")
        return None

def create_room_dict(room_name, pipeline):
    """Create a dictionary to store room information"""
    return {
        'name': room_name,
        'pipeline': pipeline,
        'participants': set(),
        'messages': []
    }

def get_local_ip():
    """Get the local network IP address of the machine."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return local_ip
    except Exception as e:
        logger.error(f"Error obtaining local IP: {str(e)}", exc_info=True)
        return "Unable to determine local IP"

def get_all_local_ips():
    """Get all possible local network IPs of the machine."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return [local_ip]   
    except Exception as e:
        print(f"Error obtaining local IPs: {e}")
        return []
