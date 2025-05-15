from flask import Blueprint, render_template, session, current_app, redirect, url_for, flash, request
from ..services.experiment_manager import ExperimentManager
from ..models.web_config import WebBotConfig
from ..services.personality import default_personality

chat_bp = Blueprint('chat', __name__)

# Create a singleton instance of experiment manager
_experiment_manager = None

def get_experiment_manager():
    """Get or create the experiment manager instance"""
    global _experiment_manager
    if _experiment_manager is None:
        config = WebBotConfig(
            openai_api_key=current_app.config['OPENAI_API_KEY'],
            chatgpt_model=current_app.config.get('CHATGPT_MODEL', 'gpt-3.5-turbo')
        )
        _experiment_manager = ExperimentManager(config)
    return _experiment_manager

@chat_bp.route('/room/<room_name>')
def room(room_name):
    """Chat room interface"""
    current_app.logger.info(f"Accessing room {room_name}")
    
    # Check if user is logged in
    if 'user_email' not in session:
        current_app.logger.warning("No user_email in session")
        return redirect(url_for('experiment.login'))
    
    # Verify room name matches session
    if session.get('room_name') != room_name:
        current_app.logger.warning(f"Room name mismatch: session={session.get('room_name')}, requested={room_name}")
        flash('You are not authorized to access this room.', 'error')
        return redirect(url_for('experiment.login'))
    
    # Get room info
    experiment_manager = get_experiment_manager()
    room_info = experiment_manager.experiment_data['rooms'].get(room_name)
    if not room_info:
        current_app.logger.error(f"Room {room_name} not found in experiment data")
        flash('Error: Room not found.', 'error')
        return redirect(url_for('experiment.login'))
    
    # Get pipeline from memory
    pipeline = experiment_manager.get_pipeline(room_name)
    if not pipeline:
        current_app.logger.error(f"Pipeline not found for room {room_name}")
        flash('Error: Chat room not properly initialized.', 'error')
        return redirect(url_for('experiment.login'))
    
    # Render chat template
    return render_template('chat.html',
        room_name=room_name,
        username=session['nickname'],
        room_id=room_name,
        share_url=request.url,
        participants=experiment_manager.get_team_members(session['team_id']),
        task=session['task'],
        condition=session['condition']
    ) 