from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, current_app
from ..services.experiment_manager import ExperimentManager
from ..models.web_config import WebBotConfig
from ..models.models import Message
from ..state import active_rooms
import time
import os
from functools import wraps
import logging

logger = logging.getLogger(__name__)

experiment_bp = Blueprint('experiment', __name__)

# Create a singleton instance of experiment manager
_experiment_manager = None

def check_setup_auth(username, password):
    """Check if the provided credentials match the environment variables"""
    expected_username = os.environ.get('SETUP_USERNAME')
    expected_password = os.environ.get('SETUP_PASSWORD')
    return username == expected_username and password == expected_password

def setup_auth_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('setup_authenticated'):
            return redirect(url_for('experiment.setup_login'))
        return f(*args, **kwargs)
    return decorated_function

def get_experiment_manager():
    """Get or create the experiment manager instance"""
    global _experiment_manager
    if _experiment_manager is None:
        config = WebBotConfig(
            openai_api_key=current_app.config['OPENAI_API_KEY'],
            chatgpt_model=current_app.config.get('CHATGPT_MODEL', 'gpt-3.5-turbo'),
            sqlite_db_name='chat_history.db'  # Ensure database name is set
        )
        # Database manager will be initialized in WebBotConfig.__post_init__
        _experiment_manager = ExperimentManager(config)
    return _experiment_manager

@experiment_bp.route('/setup_login', methods=['GET', 'POST'])
def setup_login():
    """Handle setup authentication"""
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        
        if check_setup_auth(username, password):
            session['setup_authenticated'] = True
            return redirect(url_for('experiment.setup_experiment'))
        else:
            return render_template('experiment/setup_login.html', error="Invalid credentials")
    
    return render_template('experiment/setup_login.html')

@experiment_bp.route('/setup', methods=['GET', 'POST'])
@setup_auth_required
def setup_experiment():
    """Set up a new experiment"""
    if request.method == 'POST':
        form_url = request.form.get('form_url')
        team_size = int(request.form.get('team_size', 3))
        task = request.form.get('task')
        timer = int(request.form.get('timer', 30))
        answer_sheet_url = request.form.get('answer_sheet_url')
        control_survey_url = request.form.get('control_survey_url')
        treatment_survey_url = request.form.get('treatment_survey_url')
        
        # Extract persona configuration
        persona_config = {
            'name': request.form.get('persona_name', 'AI Teammate'),
            'description': request.form.get('persona_description', 'A helpful and professional AI teammate focused on clear communication and effective collaboration.'),
            'backstory': request.form.get('persona_backstory', 'A Gen-Z student in Drew Bailey\'s class at UC Irvine.'),
            'education_level': request.form.get('persona_education_level', 'undergraduate'),
            'domain_expertise': [d.strip() for d in request.form.get('persona_domain_expertise', '').split(',') if d.strip()],
            'communication_style': request.form.get('persona_communication_style', 'standard'),
            'personality_traits': {
                'adjustment': int(request.form.get('trait_adjustment', 50)),
                'self_esteem': int(request.form.get('trait_self_esteem', 50)),
                'dominance': int(request.form.get('trait_dominance', 50)),
                'affiliation': int(request.form.get('trait_affiliation', 50)),
                'social_perceptiveness': int(request.form.get('trait_social_perceptiveness', 50)),
                'expressivity': int(request.form.get('trait_expressivity', 50)),
                'flexibility': int(request.form.get('trait_flexibility', 50)),
                'trust': int(request.form.get('trait_trust', 50)),
                'cooperation': int(request.form.get('trait_cooperation', 50)),
                'dependability': int(request.form.get('trait_dependability', 50)),
                'achievement': int(request.form.get('trait_achievement', 50))
            }
        }
        
        try:
            experiment_manager = get_experiment_manager()
            experiment_info = experiment_manager.setup_experiment(
                form_url=form_url,
                team_size=team_size,
                task=task,
                timer=timer,
                answer_sheet_url=answer_sheet_url,
                control_survey_url=control_survey_url,
                treatment_survey_url=treatment_survey_url,
                persona_config=persona_config
            )
            
            # Format team information for display
            formatted_teams = {}
            for team_id, team_data in experiment_info['teams'].items():
                team_name = f"Team {team_id}"
                formatted_teams[team_name] = {
                    'condition': team_data['condition'],
                    'members': team_data['members'],
                    'nicknames': team_data['nicknames']
                }
            
            return jsonify({
                'success': True,
                'experiment_id': experiment_info['experiment_id'],
                'teams': formatted_teams,
                'start_time': experiment_info['start_time'],  # Send raw timestamp
                'end_time': experiment_info['end_time'],      # Send raw timestamp
                'duration_minutes': experiment_info['duration_minutes']
            })
        except Exception as e:
            current_app.logger.error(f"Error setting up experiment: {str(e)}")
            return jsonify({
                'success': False,
                'error': str(e)
            }), 500
    
    return render_template('experiment/setup.html')

@experiment_bp.route('/login', methods=['GET', 'POST'])
def login():
    """Handle user login and room assignment"""
    if request.method == 'POST':
        email = request.form.get('email')
        current_app.logger.info(f"Login attempt for email: {email}")
        
        # Get user's room information
        experiment_manager = get_experiment_manager()
        room_info = experiment_manager.get_user_room(email)
        
        if room_info:
            current_app.logger.info(f"Found room info for {email}: {room_info}")
            
            # Check if experiment has ended
            try:
                room_name = room_info['room_name']
                room_data = experiment_manager.db_manager.get_room_info(room_name)
                
                if room_data and 'end_time' in room_data:
                    end_time = float(room_data['end_time'])
                    current_time = time.time()
                    
                    if current_time >= end_time:
                        current_app.logger.info(f"Experiment has ended for room {room_name} (end_time: {end_time}, current: {current_time})")
                        return render_template('experiment/login.html', 
                                            error="This experiment has ended. Thank you for your participation.")
                
            except Exception as e:
                current_app.logger.error(f"Error checking experiment end time: {str(e)}")
            
            # Store user info in database
            try:
                if not hasattr(experiment_manager.config, 'db_manager'):
                    # Initialize database manager if not present
                    from ..services.database_manager import DatabaseManager
                    experiment_manager.config.db_manager = DatabaseManager(experiment_manager.config)
                    current_app.logger.info("Initialized database manager")
                
                # Update user's last active timestamp
                experiment_manager.config.db_manager.update_user_activity(email)
                current_app.logger.info(f"Updated activity timestamp for user {email}")
                
                # Store user info in session
                session['user_email'] = email
                session['nickname'] = room_info['nickname']
                session['room_name'] = room_info['room_name']
                session['team_id'] = room_info['team_id']
                session['condition'] = room_info['condition']
                session['task'] = room_info['task']
                
                # Redirect to chat room
                return redirect(url_for('chat.room', room_name=room_info['room_name']))
                
            except Exception as e:
                current_app.logger.error(f"Error saving user info to database: {str(e)}", exc_info=True)
                # Even if database save fails, try to proceed with session
                session['user_email'] = email
                session['nickname'] = room_info['nickname']
                session['room_name'] = room_info['room_name']
                session['team_id'] = room_info['team_id']
                session['condition'] = room_info['condition']
                session['task'] = room_info['task']
                return redirect(url_for('chat.room', room_name=room_info['room_name']))
        
        current_app.logger.warning(f"No room found for email: {email}")
        return render_template('experiment/login.html', error="Email not found in experiment")
    
    return render_template('experiment/login.html')

@experiment_bp.route('/team/<team_id>')
def team_info(team_id):
    """Get information about a team"""
    experiment_manager = get_experiment_manager()
    members = experiment_manager.get_team_members(team_id)
    return jsonify({
        'team_id': team_id,
        'members': members
    })

@experiment_bp.route('/broadcast', methods=['POST'])
@setup_auth_required
def broadcast_message():
    """Broadcast a message to all active chatrooms"""
    try:
        data = request.get_json()
        message = data.get('message', '').strip()
        
        if not message:
            return jsonify({
                'success': False,
                'error': 'Message cannot be empty'
            }), 400
        
        # Get socketio instance from app config (with fallback to direct import)
        socketio = current_app.config.get('socketio')
        if not socketio:
            # Fallback: try to import socketio directly from app module
            try:
                from app import socketio as app_socketio
                socketio = app_socketio
                # Store it in config for future use
                current_app.config['socketio'] = socketio
            except (ImportError, AttributeError):
                logger.error("SocketIO instance not found in app config and could not be imported from app module")
                return jsonify({
                    'success': False,
                    'error': 'SocketIO not initialized. Please ensure the app was started correctly.'
                }), 500
        
        # Get experiment manager and all rooms
        experiment_manager = get_experiment_manager()
        rooms = experiment_manager.experiment_data.get('rooms', {})
        
        if not rooms:
            logger.warning("Broadcast attempted but no rooms found in experiment data. Make sure the experiment has been set up and rooms have been created.")
            return jsonify({
                'success': False,
                'error': 'No rooms found in experiment. Please ensure the experiment has been set up and rooms have been initialized.'
            }), 404
        
        # Create broadcast message data
        timestamp = time.time()
        message_data = {
            'user': 'System',
            'user_id': 'system',
            'text': message,
            'timestamp': timestamp,
            'message_id': f"system:broadcast:{timestamp}"
        }
        
        # Broadcast to all rooms
        rooms_sent = 0
        db_manager = experiment_manager.config.db_manager
        
        for room_name in rooms.keys():
            try:
                # Emit message via SocketIO
                socketio.emit('message', message_data, room=room_name)
                
                # Save message to database for persistence
                try:
                    broadcast_msg = Message(
                        user_id='system',
                        channel_name=room_name,
                        content=message,
                        ts=timestamp,
                        role='system',
                        type='chat'
                    )
                    db_manager.save_message(broadcast_msg)
                    logger.info(f"Saved broadcast message to database for room {room_name}")
                    
                    # Also add to memory manager so AI can see it
                    try:
                        room = active_rooms.get(room_name)
                        if room and room.get('pipeline') and hasattr(room['pipeline'], 'memory_manager'):
                            # Add broadcast message to memory manager for AI context
                            user_profile_dict = {
                                'user_id': 'system',
                                'name': 'System',
                                'room_id': room_name
                            }
                            room['pipeline'].memory_manager.add_message(broadcast_msg, user_profile_dict)
                            logger.info(f"Added broadcast message to memory manager for room {room_name}")
                    except Exception as mem_error:
                        logger.warning(f"Could not add broadcast message to memory manager for room {room_name}: {str(mem_error)}")
                        # Continue even if memory manager add fails
                        
                except Exception as db_error:
                    logger.error(f"Error saving broadcast message to database for room {room_name}: {str(db_error)}")
                    # Continue even if database save fails
                
                rooms_sent += 1
                logger.info(f"Broadcast message sent to room {room_name}")
            except Exception as e:
                logger.error(f"Error sending broadcast to room {room_name}: {str(e)}")
        
        return jsonify({
            'success': True,
            'rooms_sent': rooms_sent,
            'total_rooms': len(rooms)
        })
        
    except Exception as e:
        current_app.logger.error(f"Error broadcasting message: {str(e)}")
        return jsonify({
            'success': False,
            'error': str(e)
        }), 500 