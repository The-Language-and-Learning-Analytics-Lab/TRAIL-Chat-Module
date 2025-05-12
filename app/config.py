import os
from pathlib import Path
import shutil
import json
from .utils.ssm_config import load_ssm_parameters

def configure_app(app):
    """Configure application settings"""
    # Load environment variables from SSM
    load_ssm_parameters()
    
    # Basic Flask config
    app.secret_key = os.environ.get('SECRET_KEY', os.urandom(24))
    app.config['SESSION_COOKIE_SECURE'] = os.environ.get('SESSION_COOKIE_SECURE', 'False').lower() == 'true'
    app.config['SESSION_COOKIE_HTTPONLY'] = os.environ.get('SESSION_COOKIE_HTTPONLY', 'False').lower() == 'true'
    app.config['PERMANENT_SESSION_LIFETIME'] = int(os.environ.get('PERMANENT_SESSION_LIFETIME', 3600))
    
    # Ensure required directories
    current_dir = Path(__file__).parent
    config_dir = current_dir / 'config'
    data_dir = current_dir / 'data'
    cache_dir = current_dir / 'cache'
    
    config_dir.mkdir(exist_ok=True)
    data_dir.mkdir(exist_ok=True)
    cache_dir.mkdir(exist_ok=True)