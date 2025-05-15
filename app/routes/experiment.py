from flask import Blueprint, render_template, request, jsonify, session, redirect, url_for, current_app
from ..services.experiment_manager import ExperimentManager
from ..models.web_config import WebBotConfig

experiment_bp = Blueprint('experiment', __name__)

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

@experiment_bp.route('/setup', methods=['GET', 'POST'])
def setup_experiment():
    """Set up a new experiment"""
    if request.method == 'POST':
        form_url = request.form.get('form_url')
        team_size = int(request.form.get('team_size', 3))
        task = request.form.get('task')
        
        try:
            experiment_manager = get_experiment_manager()
            experiment_info = experiment_manager.setup_experiment(form_url, team_size, task)
            return jsonify({
                'success': True,
                'experiment_id': experiment_info['experiment_id'],
                'teams': experiment_info['teams']
            })
        except Exception as e:
            current_app.logger.error(f"Error setting up experiment: {str(e)}", exc_info=True)
            return jsonify({
                'success': False,
                'error': str(e)
            }), 400
    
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
            # Store user info in session
            session['user_email'] = email
            session['nickname'] = room_info['nickname']
            session['room_name'] = room_info['room_name']
            session['team_id'] = room_info['team_id']
            session['condition'] = room_info['condition']
            session['task'] = room_info['task']
            
            # Redirect to chat room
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