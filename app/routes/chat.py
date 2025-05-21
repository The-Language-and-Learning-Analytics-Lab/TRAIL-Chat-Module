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
    
    # Try to get user assignment if room info is missing
    if not room_info:
        current_app.logger.warning(f"Room {room_name} not found in experiment data, attempting to restore from user assignment")
        user_room = experiment_manager.get_user_room(session['user_email'])
        if user_room:
            # Create room info from user assignment
            room_info = {
                'team_id': user_room['team_id'],
                'condition': user_room['condition'],
                'task': user_room['task'],
                'start_time': time.time(),  # Set start time to now
                'end_time': time.time() + (user_room.get('duration_minutes', 30) * 60),  # Default to 30 minutes if not specified
                'duration_minutes': user_room.get('duration_minutes', 30)  # Default to 30 minutes if not specified
            }
            # Add room to experiment data
            experiment_manager.experiment_data['rooms'][room_name] = room_info
            experiment_manager._save_experiment_data()
            current_app.logger.info(f"Restored room {room_name} from user assignment")
        else:
            current_app.logger.error(f"Room {room_name} not found in experiment data")
            flash('Error: Room not found.', 'error')
            return redirect(url_for('experiment.login'))
    
    # Check if experiment has ended
    try:
        current_time = time.time()
        end_time = float(room_info['end_time'])
        
        if current_time >= end_time:
            current_app.logger.info(f"Experiment has ended for room {room_name} (end_time: {end_time}, current: {current_time})")
            # Clean up room resources
            if room_name in experiment_manager.active_pipelines:
                try:
                    pipeline = experiment_manager.active_pipelines[room_name]
                    if pipeline:
                        pipeline.stop()
                    experiment_manager.active_pipelines.pop(room_name, None)
                    active_rooms.pop(room_name, None)
                    current_app.logger.info(f"Cleaned up resources for ended room {room_name}")
                except Exception as e:
                    current_app.logger.error(f"Error cleaning up room resources: {str(e)}")
            
            flash('This experiment has ended. Thank you for your participation.', 'info')
            return redirect(url_for('experiment.login'))
            
    except (ValueError, KeyError) as e:
        current_app.logger.error(f"Error checking experiment end time: {str(e)}")
    
    # Get or create pipeline
    pipeline = experiment_manager.get_pipeline(room_name)
    if not pipeline:
        current_app.logger.warning(f"Pipeline not found for room {room_name}, attempting to create")
        try:
            if room_info['condition'] == 'treatment':
                pipeline = WebPipeline(experiment_manager.config, room_name, room_info['task'], personality=default_personality)
            else:
                pipeline = ControlPipeline(experiment_manager.config, room_name, room_info['task'])
            
            # Store pipeline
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
        duration_minutes=room_info['duration_minutes']
    ) 