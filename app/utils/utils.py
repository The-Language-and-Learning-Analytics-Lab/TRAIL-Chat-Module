import socket
import os
from ..models.web_config import WebBotConfig
from ..pipelines.web_pipeline import WebPipeline
import logging

logger = logging.getLogger(__name__)

def create_pipeline(room_name=None, task=None):
    """Create a new pipeline instance"""
    try:
        config = WebBotConfig.from_env(os.environ)
        if not config.openai_api_key:
            raise ValueError("OpenAI API key is not set")
        
        # Create pipeline without room name initially
        pipeline = WebPipeline(config=config, room_name=room_name, task=task)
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
        # Get the preferred outbound IP
        preferred_ip = get_local_ip()
        
        # Also get all available IPs
        import socket
        hostname = socket.gethostname()
        all_ips = socket.gethostbyname_ex(hostname)[2]
        
        # Add loopback address for local testing
        all_ips.append('127.0.0.1')
        
        # Ensure preferred IP is included and at the front
        if preferred_ip in all_ips:
            all_ips.remove(preferred_ip)
        all_ips.insert(0, preferred_ip)
        
        return all_ips
    except Exception as e:
        logger.error(f"Error obtaining local IPs: {str(e)}", exc_info=True)
        return ["127.0.0.1"]  # Fallback to localhost
