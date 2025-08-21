from flask import Flask
from flask_socketio import SocketIO
from flask_cors import CORS
from .config import configure_app
from .routes import main_bp, api_bp
from .sockets import register_socket_handlers
from flasgger import Swagger
import logging
from .routes.experiment import experiment_bp
from .routes.chat import chat_bp
from .routes.playground_routes import playground_bp

logger = logging.getLogger(__name__)
socketio = SocketIO()

def create_app():
    """Application factory function"""
    app = Flask(__name__)
    configure_app(app)

    CORS(app, origins=["http://localhost:5173"])
    
    # Register Blueprints with URL prefixes
    app.register_blueprint(main_bp, url_prefix='/')  # Main routes at root
    app.register_blueprint(api_bp, url_prefix='/api')  # API routes under /api
    app.register_blueprint(experiment_bp, url_prefix='/experiment')
    app.register_blueprint(chat_bp, url_prefix='/chat')
    app.register_blueprint(playground_bp)
    
    # Initialize Swagger
    Swagger(app)
    
    # Initialize SocketIO
    socketio.init_app(app, cors_allowed_origins="*", async_mode='gevent')
    register_socket_handlers(socketio)
    
    return app