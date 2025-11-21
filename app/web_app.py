import gevent.monkey
# Patch everything before other imports
gevent.monkey.patch_all(thread=True, socket=True)

from flask import Flask, render_template, request, session, redirect, url_for
from flask_socketio import SocketIO
from app.routes.api import api_bp
from app.routes.main import main_bp
from app.routes.experiment import experiment_bp
from app.routes.chat import chat_bp
from app.sockets import register_socket_handlers
from app.utils.utils import get_all_local_ips
import logging
import os

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_app():
    """Create and configure the Flask application"""
    app = Flask(__name__)
    
    # Configure app
    app.config['SECRET_KEY'] = os.environ.get('FLASK_SECRET_KEY', 'default-secret-key')
    app.config['SESSION_TYPE'] = 'filesystem'
    
    # Register blueprints
    app.register_blueprint(main_bp, url_prefix='/')
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(experiment_bp, url_prefix='/experiment')
    app.register_blueprint(chat_bp, url_prefix='/chat')
    
    # Initialize SocketIO with gevent
    socketio = SocketIO(
        app,
        async_mode='gevent',
        cors_allowed_origins="*",
        ping_timeout=60,
        ping_interval=25,
        logger=True,
        engineio_logger=True
    )
    
    # Register socket handlers
    register_socket_handlers(socketio)
    
    # Store socketio instance in app config for route access
    app.config['socketio'] = socketio
    
    @app.route('/')
    def index():
        """Render the main page"""
        if 'user_email' not in session:
            return redirect(url_for('auth.login'))
        return render_template('index.html')
    
    @app.route('/health')
    def health_check():
        """Health check endpoint"""
        return {'status': 'healthy'}
    
    return app, socketio

def run_app(app, socketio, host='0.0.0.0', port=3000):
    """Run the Flask application with SocketIO"""
    try:
        logger.info(f"Starting server on {host}:{port}")
        socketio.run(
            app,
            host=host,
            port=port,
            debug=False,
            use_reloader=False,  # Disable reloader to prevent duplicate gevent workers
            log_output=True
        )
    except Exception as e:
        logger.error(f"Error starting server: {str(e)}")
        raise