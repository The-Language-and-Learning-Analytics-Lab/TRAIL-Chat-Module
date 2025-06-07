from flask import Blueprint, render_template, session, current_app, redirect, url_for, flash, request
from ..services.experiment_manager import ExperimentManager
from ..models.web_config import WebBotConfig
from ..services.personality import default_personality
from ..pipelines.web_pipeline import WebPipeline
from ..pipelines.control_pipeline import ControlPipeline
from ..state import active_rooms
from ..utils.room_utils import create_room_dict
import time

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
    # Get experiment manager
    experiment_manager = get_experiment_manager()
    
    # Verify user is logged in
    if 'user_email' not in session:
        return redirect(url_for('experiment.login'))
        
    # Get room info
    room_info = experiment_manager.experiment_data['rooms'].get(room_name)
    if not room_info:
        flash('Room not found.', 'error')
        return redirect(url_for('experiment.login'))
    
    # Get team data to find AI nickname
    team_id = room_info.get('team_id')
    ai_nickname = None
    if team_id and room_info['condition'] == 'treatment':
        team_data = experiment_manager.experiment_data['teams'].get(team_id)
        if team_data and 'nicknames' in team_data and len(team_data['nicknames']) > 0:
            ai_nickname = team_data['nicknames'][-1]  # AI nickname is always the last one
    
    # Check if experiment has ended
    try:
        current_time = time.time()
        end_time = float(room_info['end_time'])
        
        if current_time >= end_time:
            current_app.logger.info(f"Experiment has ended for room {room_name}")
            flash('This experiment has ended. Thank you for your participation.', 'info')
            return redirect(url_for('experiment.login'))
            
    except (ValueError, KeyError) as e:
        current_app.logger.error(f"Error checking experiment end time: {str(e)}")
    
    # Get or create pipeline
    pipeline = experiment_manager.get_pipeline(room_name)
    if not pipeline:
        current_app.logger.warning(f"Pipeline not found for room {room_name}, attempting to create")
        try:
            # Clean up any existing resources first
            if room_name in experiment_manager.active_pipelines:
                old_pipeline = experiment_manager.active_pipelines[room_name]
                if old_pipeline:
                    try:
                        old_pipeline.stop()
                    except Exception as e:
                        current_app.logger.error(f"Error stopping old pipeline: {str(e)}")
                experiment_manager.active_pipelines.pop(room_name, None)
            if room_name in active_rooms:
                active_rooms.pop(room_name, None)
            
            # Create new pipeline based on condition
            if room_info['condition'] == 'treatment':
                pipeline = WebPipeline(experiment_manager.config, room_name, room_info['task'], personality=default_personality)
            else:
                pipeline = ControlPipeline(experiment_manager.config, room_name, room_info['task'])
            
            # Store pipeline and create room
            experiment_manager.active_pipelines[room_name] = pipeline
            active_rooms[room_name] = create_room_dict(room_name, pipeline)
            current_app.logger.info(f"Created new pipeline for room {room_name}")
            
        except Exception as e:
            current_app.logger.error(f"Error creating pipeline for room {room_name}: {str(e)}")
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
        condition=session['condition'],
        start_time=room_info['start_time'],
        end_time=room_info['end_time'],
        duration_minutes=room_info['duration_minutes'],
        ai_nickname=ai_nickname  # Pass AI nickname to template
    ) 