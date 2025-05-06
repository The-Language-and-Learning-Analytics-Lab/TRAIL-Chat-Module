import os
from pathlib import Path
import shutil
import json
from dotenv import load_dotenv
from sqlalchemy.engine import URL

def configure_app(app):
    """Configure application settings"""
    # Basic Flask config
    app.secret_key = os.urandom(24)
    app.config['SESSION_COOKIE_SECURE'] = False
    app.config['SESSION_COOKIE_HTTPONLY'] = False
    app.config['PERMANENT_SESSION_LIFETIME'] = 3600
    url = URL.create(
        "postgresql+psycopg2",
        username=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        host=os.getenv("DB_HOST"),
        port=os.getenv("DB_PORT"),
        database=os.getenv("DB_NAME"),
    )
    app.config['SQLALCHEMY_DATABASE_URI'] = url
    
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