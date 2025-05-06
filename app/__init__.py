from flask import Flask
from flask_socketio import SocketIO
from app.extensions import db
from .config import configure_app
from .routes import main_bp, api_bp
from .sockets import register_socket_handlers
from flasgger import Swagger
import logging

logger = logging.getLogger(__name__)
socketio = SocketIO(cors_allowed_origins="*", async_mode="eventlet")

def create_app():
    """Application factory function"""
    app = Flask(__name__)
    configure_app(app)
    db.init_app(app)
    
    # Register Blueprints with URL prefixes
    app.register_blueprint(main_bp, url_prefix='/')  # Main routes at root
    app.register_blueprint(api_bp, url_prefix='/api')  # API routes under /api
    
    Swagger(app)

    # Initialize Socket.IO
    socketio.init_app(app, cors_allowed_origins="*", always_connect=True)
    register_socket_handlers(socketio)
    
    # Add socketio to app context
    app.socketio = socketio
    
    return app