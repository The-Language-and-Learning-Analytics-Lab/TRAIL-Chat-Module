import os
import json
import logging
from typing import Dict, Optional, List, Tuple
from datetime import datetime
from ..utils.consent_pipeline import ConsentProcessor
from ..models.web_config import WebBotConfig
from ..pipelines.web_pipeline import WebPipeline
from ..pipelines.control_pipeline import ControlPipeline
from ..services.personality import default_personality
from names_generator import generate_name
from ..state import active_rooms
from ..utils.utils import create_room_dict

logger = logging.getLogger(__name__)

class ExperimentManager:
    """Manages experiment setup, team assignments, and chat room creation"""
    
    def __init__(self, config: WebBotConfig):
        """Initialize the experiment manager
        
        Args:
            config (WebBotConfig): Configuration for the web bot
        """
        self.config = config
        self.consent_processor = ConsentProcessor()
        self.experiment_data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'experiments')
        os.makedirs(self.experiment_data_dir, exist_ok=True)
        
        # Initialize active_pipelines dictionary
        self.active_pipelines = {}
        
        # Generate AI nickname that will be consistent across all treatment rooms
        self.ai_nickname = generate_name(style='capital')
        
        # Load existing experiment data if available
        self.experiment_data = self._load_experiment_data()
        
        # Restore pipelines from experiment data
        self._restore_pipelines(self.experiment_data)
    
    def _load_experiment_data(self) -> Dict:
        """Load experiment data from JSON file"""
        data_file = os.path.join(self.experiment_data_dir, 'experiment_data.json')
        try:
            if os.path.exists(data_file):
                with open(data_file, 'r') as f:
                    data = json.load(f)
                    # Recreate pipelines from saved data
                    self._restore_pipelines(data)
                    return data
        except json.JSONDecodeError as e:
            logger.error(f"Error loading experiment data: {str(e)}")
            # If the file is corrupted, rename it and create a new one
            backup_file = f"{data_file}.bak"
            if os.path.exists(data_file):
                os.rename(data_file, backup_file)
                logger.info(f"Backed up corrupted file to {backup_file}")
        
        # Return default empty structure
        return {
            'teams': {},
            'rooms': {},
            'user_assignments': {}
        }
    
    def _restore_pipelines(self, data: Dict):
        """Restore pipelines from experiment data"""
        logger.info("Restoring pipelines from experiment data")
        for room_name, room_info in data['rooms'].items():
            try:
                if room_info['condition'] == 'treatment':
                    pipeline = WebPipeline(self.config, room_name, room_info['task'], personality=default_personality)
                else:
                    pipeline = ControlPipeline(self.config, room_name, room_info['task'])
                
                # Store pipeline in both dictionaries
                self.active_pipelines[room_name] = pipeline
                active_rooms[room_name] = create_room_dict(room_name, pipeline)
                logger.info(f"Restored pipeline and room for {room_name}")
                
                # Verify room was added to active_rooms
                if room_name not in active_rooms:
                    logger.error(f"Failed to add room {room_name} to active_rooms")
                    # Try to add it again
                    active_rooms[room_name] = create_room_dict(room_name, pipeline)
                    logger.info(f"Retried adding room {room_name} to active_rooms")
            except Exception as e:
                logger.error(f"Error restoring pipeline for room {room_name}: {str(e)}")
                # Try to create a basic room without pipeline
                try:
                    active_rooms[room_name] = create_room_dict(room_name, None)
                    logger.info(f"Created basic room for {room_name} without pipeline")
                except Exception as e2:
                    logger.error(f"Failed to create basic room for {room_name}: {str(e2)}")
    
    def _save_experiment_data(self):
        """Save experiment data to JSON file"""
        data_file = os.path.join(self.experiment_data_dir, 'experiment_data.json')
        with open(data_file, 'w') as f:
            json.dump(self.experiment_data, f, indent=2)
        logger.info(f"Saved experiment data to {data_file}")
    
    def setup_experiment(self, form_url: str, team_size: int = 3, task: str = None) -> Dict:
        """Set up a new experiment with team assignments and chat rooms
        
        Args:
            form_url (str): URL of the Google Form for consent
            team_size (int): Target size for control teams
            task (str): Task description for the teams
            
        Returns:
            Dict: Experiment information including team assignments and room details
        """
        try:
            logger.info("Starting experiment setup")
            # Clear existing pipelines and rooms
            self.active_pipelines.clear()
            active_rooms.clear()
            
            # Process consent form and create team assignments
            assignments_df = self.consent_processor.process_consent_form(form_url, team_size)
            
            # Generate experiment ID
            experiment_id = datetime.now().strftime("%Y%m%d_%H%M%S")
            logger.info(f"Generated experiment ID: {experiment_id}")
            
            # Initialize experiment info
            experiment_info = {
                'experiment_id': experiment_id,
                'teams': {},
                'rooms': {},
                'user_assignments': {}
            }
            
            # Process each team
            for team_id in assignments_df['team_id'].unique():
                team_data = assignments_df[assignments_df['team_id'] == team_id]
                condition = team_data['condition'].iloc[0]
                
                # Create room name
                room_name = f"team_{team_id}_{experiment_id}"
                logger.info(f"Creating room {room_name} for team {team_id} ({condition})")
                
                # Create appropriate pipeline based on condition
                if condition == 'treatment':
                    # Use default personality for treatment teams
                    pipeline = WebPipeline(self.config, room_name, task, personality=default_personality)
                else:  # control
                    pipeline = ControlPipeline(self.config, room_name, task)
                
                # Store pipeline in both dictionaries
                self.active_pipelines[room_name] = pipeline
                active_rooms[room_name] = create_room_dict(room_name, pipeline)
                logger.info(f"Created pipeline and room for {room_name}")
                
                # Store team and room information (without pipeline object)
                experiment_info['teams'][team_id] = {
                    'condition': condition,
                    'members': team_data['respondent_email'].tolist(),
                    'nicknames': team_data['nickname'].tolist()
                }
                
                experiment_info['rooms'][room_name] = {
                    'team_id': team_id,
                    'condition': condition,
                    'task': task
                }
                
                # Add AI nickname for treatment teams
                if condition == 'treatment':
                    experiment_info['teams'][team_id]['members'].append('ai')
                    experiment_info['teams'][team_id]['nicknames'].append(self.ai_nickname)
                
                # Create user assignments
                for email, nickname in zip(team_data['respondent_email'], team_data['nickname']):
                    experiment_info['user_assignments'][email] = {
                        'team_id': team_id,
                        'room_name': room_name,
                        'nickname': nickname,
                        'condition': condition
                    }
            
            # Update and save experiment data
            self.experiment_data.update(experiment_info)
            self._save_experiment_data()
            logger.info("Experiment data saved successfully")
            
            # Verify pipelines and rooms were stored
            for room_name in experiment_info['rooms'].keys():
                if room_name not in self.active_pipelines:
                    logger.error(f"Pipeline missing for room {room_name}")
                elif room_name not in active_rooms:
                    logger.error(f"Room missing from active_rooms for {room_name}")
                else:
                    logger.info(f"Verified pipeline and room exist for {room_name}")
            
            return experiment_info
            
        except Exception as e:
            logger.error(f"Error setting up experiment: {str(e)}", exc_info=True)
            raise
    
    def get_pipeline(self, room_name: str):
        """Get the pipeline for a specific room"""
        logger.info(f"Getting pipeline for room {room_name}")
        pipeline = self.active_pipelines.get(room_name)
        if pipeline is None:
            logger.error(f"No pipeline found for room {room_name}")
            logger.info(f"Available pipelines: {list(self.active_pipelines.keys())}")
        else:
            logger.info(f"Found pipeline for room {room_name}")
        return pipeline
    
    def get_user_room(self, email: str) -> Optional[Dict]:
        """Get room information for a user based on their email
        
        Args:
            email (str): User's email address
            
        Returns:
            Optional[Dict]: Room information if found, None otherwise
        """
        if email in self.experiment_data['user_assignments']:
            assignment = self.experiment_data['user_assignments'][email]
            room_info = self.experiment_data['rooms'][assignment['room_name']]
            return {
                'room_name': assignment['room_name'],
                'nickname': assignment['nickname'],
                'team_id': assignment['team_id'],
                'condition': assignment['condition'],
                'task': room_info['task']
            }
        return None
    
    def get_team_members(self, team_id: str) -> List[Dict]:
        """Get list of team members with their nicknames
        
        Args:
            team_id (str): Team identifier
            
        Returns:
            List[Dict]: List of team members with their nicknames
        """
        if team_id in self.experiment_data['teams']:
            team = self.experiment_data['teams'][team_id]
            return [
                {'email': email, 'nickname': nickname}
                for email, nickname in zip(team['members'], team['nicknames'])
            ] 