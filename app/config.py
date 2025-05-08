import os
from pathlib import Path
import shutil
import json
from dotenv import load_dotenv

def configure_app(app):
    """Configure application settings"""
    # Basic Flask config
    app.secret_key = os.urandom(24)
    app.config['SESSION_COOKIE_SECURE'] = False
    app.config['SESSION_COOKIE_HTTPONLY'] = False
    app.config['PERMANENT_SESSION_LIFETIME'] = 3600
    app.config['SESSION_COOKIE_SAMESITE']="Lax"
    # Ensure required directories
    current_dir = Path(__file__).parent
    config_dir = current_dir / 'config'
    data_dir = current_dir / 'data'
    cache_dir = current_dir / 'cache'
    
    config_dir.mkdir(exist_ok=True)
    data_dir.mkdir(exist_ok=True)
    cache_dir.mkdir(exist_ok=True)
    
    # Initialize personas.json
    personas_file = config_dir / 'personas.json'
    if not personas_file.exists():
        default_persona = {
            "personas": {
                "default": {
                    "name": "AI Teammate",
                    "description": "A helpful and professional AI teammate",
                    "traits": {
                        "emotional_stability": {"level": 0.8, "description": "Maintains composure and professionalism"},
                        "extraversion": {"level": 0.6, "description": "Friendly but focused on the task"},
                        "openness": {"level": 0.7, "description": "Open to new ideas and approaches"},
                        "agreeableness": {"level": 0.7, "description": "Cooperative and supportive"},
                        "conscientiousness": {"level": 0.9, "description": "Thorough and reliable"}
                    },
                    "communication_style": {
                        "formality": 0.7,
                        "directness": 0.8,
                        "enthusiasm": 0.6,
                        "respect": 0.9,
                        "humor": 0.3
                    },
                    "response_characteristics": {
                        "response_length": "medium",
                        "technical_level": "adaptive",
                        "empathy_level": "moderate",
                        "creativity_level": "balanced"
                    }
                }
            }
        }
        
        with open(personas_file, 'w') as f:
            json.dump(default_persona, f, indent=2)
    
    # Load environment variables
    env_path = current_dir / '.env'
    load_dotenv(dotenv_path=env_path)