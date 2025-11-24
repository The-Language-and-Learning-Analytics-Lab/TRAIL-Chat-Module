from flask import Flask
from flask_socketio import SocketIO
from .config import configure_app
from .routes import main_bp, api_bp
from .sockets import register_socket_handlers
from flasgger import Swagger
import logging
from .routes.experiment import experiment_bp
from .routes.chat import chat_bp

logger = logging.getLogger(__name__)
socketio = SocketIO()

def create_app():
    """Application factory function"""
    app = Flask(__name__)
    configure_app(app)
    
    # Register Blueprints with URL prefixes
    app.register_blueprint(main_bp, url_prefix='/')  # Main routes at root
    app.register_blueprint(api_bp, url_prefix='/api')  # API routes under /api
    app.register_blueprint(experiment_bp, url_prefix='/experiment')
    app.register_blueprint(chat_bp, url_prefix='/chat')
    
    # Initialize Swagger
    Swagger(app)
    
    # Initialize SocketIO
    socketio.init_app(app, cors_allowed_origins="*", async_mode='gevent')
    register_socket_handlers(socketio)
    
    # Store socketio instance in app config for route access
    app.config['socketio'] = socketio
    
    return app