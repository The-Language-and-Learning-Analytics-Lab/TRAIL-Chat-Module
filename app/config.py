import os
from pathlib import Path
import shutil
import json
from .utils.ssm_config import load_ssm_parameters

def configure_app(app):
<<<<<<< HEAD
    """Configure the Flask application"""
    # Load environment variables from .env file
    load_dotenv()
    
    # Basic Flask configuration
    app.config['SECRET_KEY'] = os.getenv('SECRET_KEY', 'dev-secret-key')
    app.config['SESSION_COOKIE_SECURE'] = os.getenv('SESSION_COOKIE_SECURE', 'False').lower() == 'true'
    app.config['SESSION_COOKIE_HTTPONLY'] = True
    app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
    app.config['PERMANENT_SESSION_LIFETIME'] = int(os.getenv('SESSION_LIFETIME', 3600))
    
    # OpenAI configuration
    app.config['OPENAI_API_KEY'] = os.getenv('OPENAI_API_KEY')
    if not app.config['OPENAI_API_KEY']:
        raise ValueError("OPENAI_API_KEY environment variable is not set")
    
    app.config['CHATGPT_MODEL'] = os.getenv('CHATGPT_MODEL', 'gpt-3.5-turbo')
    
    # Database configuration
    app.config['SQLALCHEMY_DATABASE_URI'] = os.getenv('DATABASE_URL', 'sqlite:///app.db')
    app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
=======
    """Configure application settings"""
    # Load environment variables from SSM
    load_ssm_parameters()
    
    # Basic Flask config
    app.secret_key = os.environ.get('SECRET_KEY', os.urandom(24))
    app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() == 'true'
    app.config['SESSION_COOKIE_HTTPONLY'] = os.environ.get('SESSION_COOKIE_HTTPONLY', 'False').lower() == 'true'
    app.config['PERMANENT_SESSION_LIFETIME'] = int(os.environ.get('PERMANENT_SESSION_LIFETIME', 3600))
>>>>>>> cicd
    
    # Ensure required directories
    current_dir = Path(__file__).parent
    config_dir = current_dir / 'config'
    data_dir = current_dir / 'data'
    cache_dir = current_dir / 'cache'
    
    config_dir.mkdir(exist_ok=True)
    data_dir.mkdir(exist_ok=True)
    cache_dir.mkdir(exist_ok=True)