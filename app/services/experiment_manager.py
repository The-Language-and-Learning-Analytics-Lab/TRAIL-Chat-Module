import os
import json
import logging
from typing import Dict, Optional, List, Tuple
from datetime import datetime, timedelta
from ..utils.consent_pipeline import ConsentProcessor
from ..models.web_config import WebBotConfig
from ..pipelines.web_pipeline import WebPipeline
from ..pipelines.control_pipeline import ControlPipeline
from ..services.personality import default_personality
from ..models.personality_models import Persona, PersonalityTraits
from names_generator import generate_name
from ..state import active_rooms
from ..utils.utils import create_room_dict
import time

logger = logging.getLogger(__name__)

class ExperimentManager:
    """Manages experiment setup, team assignments, and chat room creation"""
    
    def __init__(self, config: WebBotConfig):
        """Initialize the experiment manager
        
        Args:
            config (WebBotConfig): Configuration for the web bot
        """
        self.config = config
        self.db_manager = config.db_manager  # Store db_manager reference
        
        # Generate AI nickname that will be consistent across all treatment rooms
        self.ai_nickname = generate_name(style='capital')
        
        # Initialize consent processor with consistent AI nickname
        self.consent_processor = ConsentProcessor(ai_nickname=self.ai_nickname)
        
        self.experiment_data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'experiments')
        os.makedirs(self.experiment_data_dir, exist_ok=True)
        
        # Initialize active_pipelines dictionary
        self.active_pipelines = {}
        
        # Load existing experiment data if available
        self.experiment_data = self._load_experiment_data()
        
        # Clean up any existing pipelines before restoring
        self._cleanup_existing_pipelines()
        
        # Restore pipelines from experiment data
        self._restore_pipelines(self.experiment_data)
    
    def _cleanup_existing_pipelines(self):
        """Clean up any existing pipelines before restoration"""
        try:
            # Stop all existing pipelines
            for room_name, pipeline in list(self.active_pipelines.items()):
                try:
                    if pipeline:
                        pipeline.stop()
                    self.active_pipelines.pop(room_name, None)
                    active_rooms.pop(room_name, None)
                except Exception as e:
                    logger.error(f"Error cleaning up pipeline for room {room_name}: {str(e)}")
            
            # Clear dictionaries
            self.active_pipelines.clear()
            active_rooms.clear()
            
            logger.info("Cleaned up existing pipelines")
        except Exception as e:
            logger.error(f"Error during pipeline cleanup: {str(e)}")
    
    def _load_experiment_data(self) -> Dict:
        """Load experiment data from JSON file"""
        data_file = os.path.join(self.experiment_data_dir, 'experiment_data.json')
        try:
            if os.path.exists(data_file):
                with open(data_file, 'r') as f:
                    data = json.load(f)
                    logger.info(f"Loaded experiment data from {data_file}")
                    logger.info(f"Found {len(data.get('rooms', {}))} rooms and {len(data.get('user_assignments', {}))} user assignments")
                    
                    # Validate required data structures
                    if not all(key in data for key in ['teams', 'rooms', 'user_assignments']):
                        logger.warning("Missing required data structures in experiment data")
                        data = self._create_default_data()
                    
                    # Ensure all rooms have required fields
                    for room_name, room_info in data.get('rooms', {}).items():
                        if not all(key in room_info for key in ['team_id', 'condition', 'task']):
                            logger.warning(f"Room {room_name} missing required fields")
                            # Add missing fields with default values
                            if 'team_id' not in room_info:
                                room_info['team_id'] = room_name.split('_')[1]  # Extract team ID from room name
                            if 'condition' not in room_info:
                                room_info['condition'] = 'control'  # Default to control condition
                            if 'task' not in room_info:
                                room_info['task'] = None  # Default to no task
                        logger.info(f"Validated room {room_name} ({room_info['condition']})")
                    
                    return data
        except json.JSONDecodeError as e:
            logger.error(f"Error loading experiment data: {str(e)}")
            # If the file is corrupted, rename it and create a new one
            backup_file = f"{data_file}.bak"
            if os.path.exists(data_file):
                os.rename(data_file, backup_file)
                logger.info(f"Backed up corrupted file to {backup_file}")
        except Exception as e:
            logger.error(f"Unexpected error loading experiment data: {str(e)}")
        
        # Return default empty structure
        return self._create_default_data()
    
    def _create_default_data(self) -> Dict:
        """Create default experiment data structure"""
        data = {
            'teams': {},
            'rooms': {},
            'user_assignments': {}
        }
        logger.info("Created new default experiment data structure")
        return data
    
    def _restore_pipelines(self, data: Dict):
        """Restore pipelines from experiment data"""
        logger.info("Restoring pipelines from experiment data")
        restored_count = 0
        failed_count = 0
        
        for room_name, room_info in data.get('rooms', {}).items():
            try:
                # Skip if pipeline already exists and is valid
                if room_name in self.active_pipelines and room_name in active_rooms:
                    if self.active_pipelines[room_name] is not None:
                        logger.info(f"Pipeline already exists for {room_name}, skipping restoration")
                        continue
                
                # Validate room info
                if not all(key in room_info for key in ['condition', 'task']):
                    logger.warning(f"Missing fields in room info for {room_name}, adding defaults")
                    if 'condition' not in room_info:
                        room_info['condition'] = 'control'
                    if 'task' not in room_info:
                        room_info['task'] = None
                
                # Create appropriate pipeline
                try:
                    if room_info['condition'] == 'treatment':
                        pipeline = WebPipeline(self.config, room_name, room_info['task'], personality=default_personality)
                    else:
                        pipeline = ControlPipeline(self.config, room_name, room_info['task'])
                    
                    # Store pipeline in both dictionaries
                    self.active_pipelines[room_name] = pipeline
                    active_rooms[room_name] = create_room_dict(room_name, pipeline)
                    logger.info(f"Restored pipeline and room for {room_name}")
                    restored_count += 1
                except Exception as e:
                    logger.error(f"Error creating pipeline for {room_name}: {str(e)}")
                    # Create a basic pipeline for the room based on condition
                    if room_info['condition'] == 'treatment':
                        pipeline = WebPipeline(self.config, room_name, room_info['task'], personality=default_personality)
                    else:
                        pipeline = ControlPipeline(self.config, room_name, room_info['task'])
                    self.active_pipelines[room_name] = pipeline
                    active_rooms[room_name] = create_room_dict(room_name, pipeline)
                    logger.info(f"Created basic pipeline for {room_name} with condition {room_info['condition']}")
                    restored_count += 1
                
            except Exception as e:
                logger.error(f"Error restoring pipeline for room {room_name}: {str(e)}")
                failed_count += 1
                # Try to create a basic room with appropriate pipeline based on condition
                try:
                    if room_name not in active_rooms:
                        if room_info['condition'] == 'treatment':
                            pipeline = WebPipeline(self.config, room_name, None, personality=default_personality)
                        else:
                            pipeline = ControlPipeline(self.config, room_name, None)
                        self.active_pipelines[room_name] = pipeline
                        active_rooms[room_name] = create_room_dict(room_name, pipeline)
                        logger.info(f"Created basic room for {room_name} with condition {room_info['condition']}")
                        restored_count += 1
                except Exception as e2:
                    logger.error(f"Failed to create basic room for {room_name}: {str(e2)}")
        
        logger.info(f"Pipeline restoration complete: {restored_count} restored, {failed_count} failed")
    
    def _save_experiment_data(self):
        """Save experiment data to JSON file"""
        data_file = os.path.join(self.experiment_data_dir, 'experiment_data.json')
        with open(data_file, 'w') as f:
            json.dump(self.experiment_data, f, indent=2)
        logger.info(f"Saved experiment data to {data_file}")
    
    def setup_experiment(self, form_url, team_size, task, timer, answer_sheet_url=None, control_survey_url=None, treatment_survey_url=None, persona_config=None):
        """Set up a new experiment with teams and room assignments
        
        Args:
            form_url (str): URL to the consent form
            team_size (int): Size of each team
            task (str): Task description
            timer (int): Duration in minutes
            answer_sheet_url (str, optional): URL for submitting answers
            control_survey_url (str, optional): Post-survey URL for control condition
            treatment_survey_url (str, optional): Post-survey URL for treatment condition
            persona_config (dict, optional): Configuration for AI teammate persona
            
        Returns:
            Dict: Experiment information including team assignments and room details
        """
        try:
            logger.info("Starting experiment setup")
            
            # Stop and clear all existing pipelines first
            logger.info("Stopping existing pipelines before setting up new experiment")
            for room_name, pipeline in list(self.active_pipelines.items()):
                try:
                    if pipeline:
                        logger.info(f"Stopping pipeline for room {room_name}")
                        pipeline.stop()
                except Exception as e:
                    logger.error(f"Error stopping pipeline for room {room_name}: {str(e)}")
            
            # Clear all previous experiment data
            self.experiment_data = {}
            self.active_pipelines.clear()
            active_rooms.clear()
            
            # Reset consent processor state (clear used nicknames)
            if hasattr(self.consent_processor, '_used_nicknames'):
                self.consent_processor._used_nicknames.clear()
                logger.info("Cleared consent processor used nicknames")
            
            # Delete the experiment data JSON file to prevent stale data
            data_file = os.path.join(self.experiment_data_dir, 'experiment_data.json')
            try:
                if os.path.exists(data_file):
                    os.remove(data_file)
                    logger.info(f"Deleted existing experiment data file: {data_file}")
            except Exception as e:
                logger.warning(f"Could not delete experiment data file: {str(e)}")
            
            # Clear database tables
            try:
                self.config.db_manager.execute_query("DELETE FROM users")
                self.config.db_manager.execute_query("DELETE FROM teams")
                self.config.db_manager.execute_query("DELETE FROM experiments")
                logger.info("Cleared existing data from database tables")
            except Exception as e:
                logger.error(f"Error clearing database tables: {str(e)}")
            
            # Process consent form and create team assignments
            assignments_df = self.consent_processor.process_consent_form(form_url, team_size)
            
            # Create persona from config if provided, otherwise use default
            if persona_config:
                traits = PersonalityTraits(
                    adjustment=persona_config.get('personality_traits', {}).get('adjustment', 50),
                    self_esteem=persona_config.get('personality_traits', {}).get('self_esteem', 50),
                    dominance=persona_config.get('personality_traits', {}).get('dominance', 50),
                    affiliation=persona_config.get('personality_traits', {}).get('affiliation', 50),
                    social_perceptiveness=persona_config.get('personality_traits', {}).get('social_perceptiveness', 50),
                    expressivity=persona_config.get('personality_traits', {}).get('expressivity', 50),
                    flexibility=persona_config.get('personality_traits', {}).get('flexibility', 50),
                    trust=persona_config.get('personality_traits', {}).get('trust', 50),
                    cooperation=persona_config.get('personality_traits', {}).get('cooperation', 50),
                    dependability=persona_config.get('personality_traits', {}).get('dependability', 50),
                    achievement=persona_config.get('personality_traits', {}).get('achievement', 50)
                )
                experiment_persona = Persona(
                    name=persona_config.get('name', 'AI Teammate'),
                    description=persona_config.get('description', 'A helpful and professional AI teammate.'),
                    backstory=persona_config.get('backstory', ''),
                    personality_traits=traits,
                    education_level=persona_config.get('education_level', 'undergraduate'),
                    domain_expertise=persona_config.get('domain_expertise', []),
                    communication_style=persona_config.get('communication_style', 'standard'),
                    response_characteristics={'response_length': 'medium'}
                )
                logger.info(f"Created custom persona: {experiment_persona.name}")
            else:
                experiment_persona = default_personality
                logger.info("Using default persona")
            
            # Generate experiment ID
            experiment_id = f"exp_{int(time.time())}"
            logger.info(f"Generated experiment ID: {experiment_id}")
            
            # Calculate experiment times
            start_time = time.time()
            end_time = start_time + (timer * 60)
            
            # Ensure URLs are not None
            answer_sheet_url = answer_sheet_url or ''
            control_survey_url = control_survey_url or ''
            treatment_survey_url = treatment_survey_url or ''
            
            # Save experiment to database
            experiment_data = {
                'id': experiment_id,
                'form_url': form_url,
                'team_size': team_size,
                'task': task,
                'timer': timer,
                'answer_sheet_url': answer_sheet_url,
                'control_survey_url': control_survey_url,
                'treatment_survey_url': treatment_survey_url,
                'start_time': start_time,
                'end_time': end_time
            }
            self.config.db_manager.save_experiment(experiment_data)
            logger.info(f"Saved experiment {experiment_id} to database")
            
            # Initialize experiment data
            self.experiment_data = {
                'experiment_id': experiment_id,
                'form_url': form_url,
                'team_size': team_size,
                'task': task,
                'timer': timer,
                'answer_sheet_url': answer_sheet_url,
                'control_survey_url': control_survey_url,
                'treatment_survey_url': treatment_survey_url,
                'start_time': start_time,
                'end_time': end_time,
                'teams': {},
                'rooms': {},
                'user_assignments': {}
            }
            
            # Get current time for user timestamps
            current_time = time.time()
            
            # Process each team
            for team_id in assignments_df['team_id'].unique():
                team_data = assignments_df[assignments_df['team_id'] == team_id]
                condition = team_data['condition'].iloc[0]
                
                # Create room name
                room_name = f"team_{team_id}_{experiment_id}"
                logger.info(f"Creating room {room_name} for team {team_id} ({condition})")
                
                # Prepare team members data
                members = []
                for email, nickname in zip(team_data['respondent_email'], team_data['nickname']):
                    members.append({
                        'email': email,
                        'nickname': nickname,
                        'role': 'human'
                    })
                
                # Add AI member for treatment teams
                if condition == 'treatment':
                    # Get AI nickname from assignments DataFrame
                    ai_row = team_data[team_data['respondent_email'] == 'assistant']
                    if not ai_row.empty:
                        ai_nickname = ai_row['nickname'].iloc[0]
                        members.append({
                            'email': 'assistant',
                            'nickname': ai_nickname,
                            'role': 'ai'
                        })
                
                # Save team to database
                team_db_data = {
                    'id': team_id,
                    'experiment_id': experiment_id,
                    'condition': condition,
                    'room_name': room_name,
                    'members': members
                }
                self.config.db_manager.save_team(team_db_data)
                logger.info(f"Saved team {team_id} to database")
                
                # Create appropriate pipeline based on condition
                if condition == 'treatment':
                    pipeline = WebPipeline(self.config, room_name, task, personality=experiment_persona)
                else:  # control
                    pipeline = ControlPipeline(self.config, room_name, task)
                
                # Save AI user to database after pipeline is created (for treatment teams)
                if condition == 'treatment':
                    ai_row = team_data[team_data['respondent_email'] == 'assistant']
                    if not ai_row.empty:
                        ai_nickname = ai_row['nickname'].iloc[0]
                        try:
                            self.config.db_manager.save_user({
                                'user_id': 'assistant',
                                'email': 'assistant',
                                'nickname': ai_nickname,
                                'room_id': room_name,
                                'team_id': team_id,
                                'condition': condition,
                                'timestamp': current_time
                            })
                            logger.info(f"Added AI user {ai_nickname} to users table for room {room_name}")
                        except Exception as e:
                            logger.error(f"Error adding AI user to database: {str(e)}")
                
                # Store pipeline in both dictionaries
                self.active_pipelines[room_name] = pipeline
                active_rooms[room_name] = create_room_dict(room_name, pipeline)
                logger.info(f"Created pipeline and room for {room_name}")
                
                # Store team and room information
                self.experiment_data['teams'][team_id] = {
                    'condition': condition,
                    'members': team_data['respondent_email'].tolist(),
                    'nicknames': team_data['nickname'].tolist()
                }
                
                # Add AI teammate to treatment teams' information
                if condition == 'treatment':
                    # Get AI nickname from assignments DataFrame
                    ai_row = team_data[team_data['respondent_email'] == 'assistant']
                    if not ai_row.empty:
                        ai_nickname = ai_row['nickname'].iloc[0]
                        # Only add AI if not already in the lists
                        if 'assistant' not in self.experiment_data['teams'][team_id]['members']:
                            self.experiment_data['teams'][team_id]['members'].append('assistant')
                            self.experiment_data['teams'][team_id]['nicknames'].append(ai_nickname)
                
                self.experiment_data['rooms'][room_name] = {
                    'team_id': team_id,
                    'condition': condition,
                    'task': task,
                    'start_time': start_time,
                    'end_time': end_time,
                    'duration_minutes': timer
                }
                
                # Initialize all users in the database
                for email, nickname in zip(team_data['respondent_email'], team_data['nickname']):
                    try:
                        pipeline.db_manager.save_user({
                            'user_id': email,
                            'email': email,
                            'nickname': nickname,
                            'room_id': room_name,
                            'team_id': team_id,
                            'condition': condition,
                            'timestamp': current_time
                        })
                        logger.info(f"Added user {nickname} ({email}) to users table for room {room_name}")
                    except Exception as e:
                        logger.error(f"Error adding user {email} to database: {str(e)}")
                
                # Create user assignments
                for email, nickname in zip(team_data['respondent_email'], team_data['nickname']):
                    self.experiment_data['user_assignments'][email] = {
                        'team_id': team_id,
                        'room_name': room_name,
                        'nickname': nickname,
                        'condition': condition
                    }
            
            # Save experiment data
            self._save_experiment_data()
            logger.info("Experiment setup completed successfully")
            
            # Return experiment info
            return {
                'experiment_id': experiment_id,
                'teams': self.experiment_data['teams'],
                'start_time': start_time,
                'end_time': end_time,
                'duration_minutes': timer
            }
            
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
        # Check if experiment_data has the required structure
        if not self.experiment_data or 'user_assignments' not in self.experiment_data:
            logger.warning("Experiment data not properly initialized - no user_assignments found")
            return None
        
        if email in self.experiment_data['user_assignments']:
            assignment = self.experiment_data['user_assignments'][email]
            room_name = assignment['room_name']
            
            # Check if room exists in rooms dict
            if 'rooms' not in self.experiment_data or room_name not in self.experiment_data['rooms']:
                logger.warning(f"Room {room_name} not found in experiment data for user {email}")
                return None
            
            room_info = self.experiment_data['rooms'][room_name]
            return {
                'room_name': room_name,
                'nickname': assignment['nickname'],
                'team_id': assignment['team_id'],
                'condition': assignment['condition'],
                'task': room_info.get('task'),
                'duration_minutes': room_info.get('duration_minutes')
            }
        return None
    
    def get_team_members(self, team_id: str) -> List[str]:
        """Get list of team member nicknames
        
        Args:
            team_id (str): Team identifier
            
        Returns:
            List[str]: List of team member nicknames only
        """
        if team_id in self.experiment_data['teams']:
            team = self.experiment_data['teams'][team_id]
            return team['nicknames']
        return [] 