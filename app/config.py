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
    app.config['SQLALCHEMY_DATABASE_URI'] = f'postgresql://{os.getenv("DB_USER")}:{os.getenv("DB_PASSWORD")}@{os.getenv("DB_HOST")}:{os.getenv("DB_PORT")}/{os.getenv("DB_NAME")}'
    
    # Ensure required directories
    current_dir = Path(__file__).parent
    config_dir = current_dir / 'config'
    data_dir = current_dir / 'data'
    cache_dir = current_dir / 'cache'
    
    config_dir.mkdir(exist_ok=True)
    data_dir.mkdir(exist_ok=True)
    cache_dir.mkdir(exist_ok=True)
    
    # Load environment variables
    env_path = current_dir / '.env'
    load_dotenv(dotenv_path=env_path)