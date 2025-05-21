import gevent.monkey
# Patch everything before other imports
gevent.monkey.patch_all(thread=True, socket=True)

from flask import Flask, render_template, request, session, redirect, url_for
from flask_socketio import SocketIO
from .routes.api import api_bp
from .routes.auth import auth_bp
from .routes.experiment import experiment_bp
from .sockets import register_socket_handlers
from .utils.utils import get_all_local_ips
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
    app.register_blueprint(api_bp, url_prefix='/api')
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(experiment_bp, url_prefix='/experiment')
    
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

def run_app(app, socketio):
    """Run the Flask application with SocketIO"""
    try:
        # Get all possible local IPs
        host_ips = get_all_local_ips()
        logger.info(f"Available host IPs: {host_ips}")
        
        # Use the first IP (preferred outbound)
        host = host_ips[0]
        port = int(os.environ.get('PORT', 5000))
        
        logger.info(f"Starting server on {host}:{port}")
        socketio.run(
            app,
            host=host,
            port=port,
            debug=True,
            use_reloader=False,  # Disable reloader to prevent duplicate gevent workers
            log_output=True
        )
    except Exception as e:
        logger.error(f"Error starting server: {str(e)}")
        raise

if __name__ == '__main__':
    app, socketio = create_app()
    run_app(app, socketio) 