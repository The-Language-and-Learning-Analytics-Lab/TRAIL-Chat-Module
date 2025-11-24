import os
import sqlite3
import logging
from typing import Dict, Optional, List
from datetime import datetime
from ..models.models import Message, BotConfig
from ..models.memory_models import LongTermMemory
from ..models.personality_models import Persona
from ..services.personality import Personality  # Backward compatibility
from gevent.lock import BoundedSemaphore
import json
from pathlib import Path
import time
import uuid

logger = logging.getLogger(__name__)

class DatabaseManager:
    def __init__(self, config: BotConfig):
        self.config = config
        self.lock = BoundedSemaphore(1)
        self._init_databases()
        
    def _init_databases(self):
        """Initialize all required databases and tables"""
        try:
            self._init_sqlite()
            logger.info("Successfully initialized all databases")
        except Exception as e:
            logger.error(f"Error initializing databases: {str(e)}")
            raise
        
    def _init_sqlite(self):
        """Initialize SQLite database and create required tables"""
        try:
            # Get database name from config, handling both WebBotConfig and BotConfig
            if hasattr(self.config, 'sqlite_db_name'):
                db_name = self.config.sqlite_db_name
            else:
                db_name = getattr(self.config, 'sqDB_NAME', 'chat_history.db')
            
            # Use the correct data directory path
            data_dir = Path(__file__).parent.parent / "data"
            db_path = data_dir / db_name
            
            # Ensure data directory exists
            data_dir.mkdir(parents=True, exist_ok=True)
            
            # Initialize database connection
            self.db = sqlite3.connect(str(db_path))
            self.db.row_factory = sqlite3.Row
            
            # Initialize tables
            self._initialize_tables()
            
            logger.info(f"Successfully initialized SQLite database at {db_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error initializing SQLite database: {str(e)}")
            return False
    
    def _get_db_path(self) -> Path:
        """Get the database path handling both config types"""
        data_dir = Path(__file__).parent.parent / "data"
        if hasattr(self.config, 'sqlite_db_name'):
            db_name = self.config.sqlite_db_name
        else:
            db_name = getattr(self.config, 'sqDB_NAME', 'chat_history.db')
        return data_dir / db_name

    def save_user(self, user_data: Dict) -> None:
        """Save or update user information
        
        Args:
            user_data (Dict): Dictionary containing user information with fields:
                - user_id: User's ID (usually email)
                - email: User's email
                - nickname: User's nickname
                - room_id: Room ID
                - team_id: Team ID
                - condition: User's condition (treatment/control)
                - timestamp: Current timestamp
        """
        with self.lock:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                current_time = time.time()
                
                # Validate required fields
                required_fields = ['user_id', 'email', 'nickname', 'room_id', 'team_id', 'condition']
                missing_fields = [field for field in required_fields if field not in user_data]
                if missing_fields:
                    raise ValueError(f"Missing required fields: {', '.join(missing_fields)}")
                
                # Try to update existing user
                cursor.execute('''
                    UPDATE users 
                    SET email = ?, nickname = ?, room_id = ?, team_id = ?, 
                        condition = ?, timestamp = ?, last_active = ?
                    WHERE user_id = ?
                ''', (
                    user_data['email'], user_data['nickname'], user_data['room_id'],
                    user_data['team_id'], user_data['condition'], 
                    user_data.get('timestamp', current_time), current_time,
                    user_data['user_id']
                ))
                
                # If no user was updated, insert new user
                if cursor.rowcount == 0:
                    cursor.execute('''
                        INSERT INTO users (
                            user_id, email, nickname, room_id, team_id,
                            condition, timestamp, last_active
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        user_data['user_id'], user_data['email'], user_data['nickname'],
                        user_data['room_id'], user_data['team_id'], user_data['condition'],
                        user_data.get('timestamp', current_time), current_time
                    ))
                
                conn.commit()
                logger.info(f"Saved user information for {user_data['nickname']} ({user_data['email']})")
                
            except Exception as e:
                logger.error(f"Error saving user: {str(e)}")
                conn.rollback()
                raise
            finally:
                cursor.close()
                conn.close()

    def get_user_by_email(self, email: str) -> Optional[Dict]:
        """Get user information by email
        
        Args:
            email (str): User's email address
            
        Returns:
            Optional[Dict]: User information if found, None otherwise
        """
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT user_id, email, nickname, room_id, team_id, condition, timestamp
                FROM users WHERE email = ?
            ''', (email,))
            result = cursor.fetchone()
            
            if result:
                return {
                    'user_id': result[0],
                    'email': result[1],
                    'nickname': result[2],
                    'room_id': result[3],
                    'team_id': result[4],
                    'condition': result[5],
                    'timestamp': result[6]
                }
            return None
            
        finally:
            cursor.close()
            conn.close()
    
    def get_user_nickname(self, user_id: str) -> Optional[str]:
        """Get user's nickname from database
        
        Args:
            user_id (str): User's ID (usually email)
            
        Returns:
            Optional[str]: User's nickname if found, None otherwise
        """
        if not user_id:
            return None
            
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # Try exact match first
            cursor.execute('SELECT nickname FROM users WHERE user_id = ?', (user_id,))
            result = cursor.fetchone()
            if result:
                return result[0]
                
            # If no exact match, try matching email
            cursor.execute('SELECT nickname FROM users WHERE email = ?', (user_id,))
            result = cursor.fetchone()
            return result[0] if result else None
            
        except Exception as e:
            logger.error(f"Error getting user nickname: {str(e)}")
            return None
        finally:
            cursor.close()
            conn.close()
    
    def get_room_users(self, room_id: str) -> List[Dict]:
        """Get all users in a room
        
        Args:
            room_id (str): Room ID
            
        Returns:
            List[Dict]: List of user information dictionaries
        """
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT user_id, email, nickname, team_id, condition, timestamp
                FROM users WHERE room_id = ?
            ''', (room_id,))
            results = cursor.fetchall()
            
            return [{
                'user_id': row[0],
                'email': row[1],
                'nickname': row[2],
                'team_id': row[3],
                'condition': row[4],
                'timestamp': row[5]
            } for row in results]
            
        finally:
            cursor.close()
            conn.close()
    
    def update_user_activity(self, user_id: str) -> None:
        """Update user's last active timestamp
        
        Args:
            user_id (str): User's ID
        """
        with self.lock:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                cursor.execute('''
                    UPDATE users SET last_active = ? WHERE user_id = ?
                ''', (time.time(), user_id))
                conn.commit()
                
            except Exception as e:
                logger.error(f"Error updating user activity: {str(e)}")
                raise
            finally:
                cursor.close()
                conn.close()

    def save_message(self, message: Message) -> None:
        """Save a message to the database.
        
        Args:
            message (Message): The message object to save
        """
        try:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                # Begin immediate transaction to acquire a write lock
                cursor.execute('BEGIN IMMEDIATE')
                
                # Extract channel_name from message
                channel_name = message.channel_name
                
                # Save to history table with all necessary fields
                cursor.execute('''
                    INSERT INTO history (
                        user_id, channel_name, content, ts, type, role, nickname
                    ) VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    message.user_id,
                    channel_name,
                    message.content,
                    message.ts,
                    getattr(message, 'type', 'chat'),
                    getattr(message, 'role', 'user'),
                    self.get_user_nickname(message.user_id) or message.user_id
                ))
                
                # Get the auto-generated id if needed
                message_id = cursor.lastrowid
                
                # Commit the transaction
                conn.commit()
                
                logger.info(f"Saved message {message_id} to history for room {channel_name}")
                
            except Exception as e:
                # Rollback if there's an error
                try:
                    conn.rollback()
                except:
                    pass
                logger.error(f"Error saving message: {str(e)}")
                raise
                
        except Exception as e:
            logger.error(f"Database error saving message: {str(e)}")
            raise
            
        finally:
            cursor.close()
            conn.close()

    def get_messages(self, channel_name: str) -> List[Message]:
        """Get all messages for a channel in chronological order.
        
        Args:
            channel_name (str): The channel/room name to get messages for
            
        Returns:
            List[Message]: List of message objects
        """
        try:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            cursor = conn.cursor()
            
            # Get messages from history table
            cursor.execute('''
                SELECT user_id, content, ts, type, role
                FROM history
                WHERE channel_name = ?
                ORDER BY ts ASC
            ''', (channel_name,))
            
            messages = []
            for row in cursor.fetchall():
                messages.append(Message(
                    user_id=row['user_id'],
                    content=row['content'],
                    channel_name=channel_name,
                    ts=row['ts'],
                    type=row['type'],
                    role=row['role']
                ))
            
            logger.info(f"Retrieved {len(messages)} messages for channel {channel_name}")
            return messages
            
        except Exception as e:
            logger.error(f"Error getting messages for channel {channel_name}: {str(e)}")
            return []
            
        finally:
            cursor.close()
            conn.close()

    def save_to_history(self, message_dict: Dict) -> None:
        """Save message to history"""
        # Use a local lock instead of self.lock to prevent deadlocks
        try:
            db_path = self._get_db_path()
            # Add timeout and isolation_level parameters to prevent locking
            conn = sqlite3.connect(db_path, timeout=30.0, isolation_level=None)
            cursor = conn.cursor()
            
            try:
                # Begin immediate transaction to acquire a write lock
                cursor.execute('BEGIN IMMEDIATE')
                
                cursor.execute('''
                    INSERT INTO history (user_id, channel_name, content, ts, role, nickname)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    message_dict['user_id'],
                    message_dict['channel_name'],
                    message_dict['content'],
                    message_dict['ts'],
                    message_dict.get('role', 'user'),
                    self.get_user_nickname(message_dict['user_id']) or message_dict['user_id']
                ))
                
                # Explicitly commit the transaction
                cursor.execute('COMMIT')
                
            except Exception as e:
                # Rollback if there's an error
                try:
                    cursor.execute('ROLLBACK')
                except:
                    pass
                logger.error(f"Error saving to history: {str(e)}")
                raise
            finally:
                cursor.close()
                conn.close()
        except Exception as e:
            logger.error(f"Error in save_to_history: {str(e)}")
            # Re-raise the exception to let the caller handle it
            raise
                
    def save_context_history(self, message: Message, context: List[Dict], response: Optional[str], response_type: str) -> None:
        """Save context history"""
        with self.lock:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                cursor.execute('''
                    INSERT INTO context_history (
                        message_ts, channel_name, user_id, message_content,
                        context, response, response_type
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    message.ts,
                    message.channel_name,
                    message.user_id,
                    message.content,
                    json.dumps(context),
                    response,
                    response_type
                ))
                conn.commit()
            finally:
                cursor.close()
                conn.close()
                
    def save_long_term_memory(self, memory: LongTermMemory, channel_name: str, conversation_start: float, conversation_end: float) -> int:
        """Save long-term memory and return its ID"""
        with self.lock:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                cursor.execute('''
                    INSERT INTO long_term_memories (
                        channel_name, timestamp, summary, insights,
                        key_points, participants, conversation_start,
                        conversation_end
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    channel_name,
                    memory.timestamp,
                    memory.summary,
                    json.dumps(memory.insights),
                    json.dumps(memory.key_points),
                    json.dumps(memory.participants),
                    conversation_start,
                    conversation_end
                ))
                conn.commit()
                return cursor.lastrowid
            finally:
                cursor.close()
                conn.close()

    def get_memory(self, memory_id: int) -> Optional[LongTermMemory]:
        """Retrieve a long-term memory by its ID
        
        Args:
            memory_id (int): The ID of the memory to retrieve
            
        Returns:
            Optional[LongTermMemory]: The memory object if found, None otherwise
        """
        try:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT timestamp, summary, insights, key_points, participants
                FROM long_term_memories
                WHERE id = ?
            ''', (memory_id,))
            
            row = cursor.fetchone()
            if not row:
                return None
                
            # Parse JSON fields
            timestamp, summary, insights_json, key_points_json, participants_json = row
            insights = json.loads(insights_json)
            key_points = json.loads(key_points_json)
            participants = json.loads(participants_json)
            
            return LongTermMemory(
                timestamp=timestamp,
                summary=summary,
                insights=insights,
                key_points=key_points,
                participants=participants
            )
            
        except Exception as e:
            logger.error(f"Error retrieving memory {memory_id}: {str(e)}")
            return None
        finally:
            cursor.close()
            conn.close()

    def get_message_from_queue(self, channel_name: str) -> Optional[Dict]:
        """Get and remove message from queue"""
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # Get the oldest message for the channel
            cursor.execute('''
                SELECT user_id, channel_name, content, ts, role
                FROM new_msg_queue
                WHERE channel_name = ?
                ORDER BY ts ASC
                LIMIT 1
            ''', (channel_name,))
            
            row = cursor.fetchone()
            if not row:
                return None
            
            # Delete the retrieved message
            cursor.execute('''
                DELETE FROM new_msg_queue
                WHERE channel_name = ? AND ts = ?
            ''', (channel_name, row[3]))
            
            conn.commit()
            
            return {
                'user_id': row[0],
                'channel_name': row[1],
                'content': row[2],
                'ts': row[3],
                'role': row[4]
            }
            
        finally:
            cursor.close()
            conn.close()

    def get_history(self, options: Dict) -> List[Dict]:
        """Get message history with room_id filtering"""
        try:
            # Get a fresh connection to the database with timeout
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path, timeout=30.0)
            cursor = conn.cursor()
            
            try:
                # Base query
                query = "SELECT * FROM messages WHERE 1=1"
                params = []
                
                # Filter by room_id if provided
                if options.get('room_id'):
                    query += " AND room_id = ?"
                    params.append(options['room_id'])
                
                # Filter by channel_name if provided (alternative to room_id)
                elif options.get('channel_name'):
                    query += " AND room_id = ?"
                    params.append(options['channel_name'])
                    
                # Filter by user_id if provided
                if options.get('user_id'):
                    query += " AND user_id = ?"
                    params.append(options['user_id'])
                
                # Add timestamp constraints if provided
                if options.get('start_time'):
                    query += " AND timestamp >= ?"
                    params.append(options['start_time'])
                
                if options.get('end_time'):
                    query += " AND timestamp <= ?"
                    params.append(options['end_time'])
                
                # Add limit if provided
                if options.get('limit'):
                    query += " ORDER BY timestamp LIMIT ?"
                    params.append(options['limit'])
                else:
                    query += " ORDER BY timestamp"
                
                cursor.execute(query, params)
                rows = cursor.fetchall()
                
                # Convert to list of dictionaries
                messages = []
                for row in rows:
                    messages.append({
                        'id': row[0],
                        'content': row[1],
                        'user_id': row[2],
                        'room_id': row[3],
                        'channel_name': row[3],  # Add channel_name as alias for room_id
                        'timestamp': row[4],
                        'ts': row[4],  # Add ts as alias for timestamp
                        'type': row[5]
                    })
                    
                return messages
            finally:
                cursor.close()
                conn.close()
        except Exception as e:
            logger.error(f"Error retrieving message history: {str(e)}")
            return []

    def save_persona(self, channel_name: str, persona: Persona) -> bool:
        """Save or update a persona for a channel"""
        with self.lock:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                current_time = time.time()
                
                # Convert persona to dictionary format and then to JSON
                persona_dict = persona.to_dict()
                personality_traits = json.dumps(persona_dict["personality_traits"])
                response_characteristics = json.dumps(persona_dict["response_characteristics"])
                domain_expertise = json.dumps(persona_dict["domain_expertise"])
                communication_style = persona_dict.get("communication_style", "standard")
                backstory = persona_dict.get("backstory", "")
                education_level = persona_dict.get("education_level", "undergraduate")
                
                # Check if personas table has new columns, if not we'll need to handle migration
                # For now, we'll try to insert with all fields
                try:
                    cursor.execute("""
                        INSERT OR REPLACE INTO personas (
                            channel_name, name, description, traits, 
                            response_characteristics, communication_style,
                            backstory, education_level, domain_expertise,
                            created_at, updated_at
                        ) VALUES (
                            ?, ?, ?, ?, ?, ?, ?, ?, ?,
                            COALESCE((SELECT created_at FROM personas WHERE channel_name = ?), ?),
                            ?
                        )
                    """, (
                        channel_name, persona.name, persona.description,
                        personality_traits, response_characteristics, communication_style,
                        backstory, education_level, domain_expertise,
                        channel_name, current_time, current_time
                    ))
                except sqlite3.OperationalError:
                    # Fallback to old schema if new columns don't exist
                    cursor.execute("""
                        INSERT OR REPLACE INTO personas (
                            channel_name, name, description, traits, 
                            response_characteristics, communication_style,
                            created_at, updated_at
                        ) VALUES (
                            ?, ?, ?, ?, ?, ?, 
                            COALESCE((SELECT created_at FROM personas WHERE channel_name = ?), ?),
                            ?
                        )
                    """, (
                        channel_name, persona.name, persona.description,
                        personality_traits, response_characteristics, communication_style,
                        channel_name, current_time, current_time
                    ))
                
                conn.commit()
                logger.info(f"Saved persona for channel {channel_name}")
                return True
                
            except Exception as e:
                logger.error(f"Error saving persona: {str(e)}")
                return False
            finally:
                cursor.close()
                conn.close()

    def load_persona(self, channel_name: str) -> Optional[Persona]:
        """Load a persona for a channel"""
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            # Try to select with new columns first
            try:
                cursor.execute("""
                    SELECT name, description, traits, response_characteristics, 
                           communication_style, backstory, education_level, domain_expertise
                    FROM personas
                    WHERE channel_name = ?
                """, (channel_name,))
                row = cursor.fetchone()
                
                if row:
                    name, description, traits_json, resp_char_json, communication_style, \
                    backstory, education_level, domain_expertise_json = row
                    
                    # Parse JSON strings back to dictionaries
                    personality_traits = json.loads(traits_json)
                    response_characteristics = json.loads(resp_char_json)
                    domain_expertise = json.loads(domain_expertise_json) if domain_expertise_json else []
                    
                    # Create persona dictionary and convert to Persona object
                    persona_dict = {
                        "name": name,
                        "description": description,
                        "backstory": backstory or "",
                        "personality_traits": personality_traits,
                        "education_level": education_level or "undergraduate",
                        "domain_expertise": domain_expertise,
                        "response_characteristics": response_characteristics,
                        "communication_style": communication_style or "standard"
                    }
                    
                    return Persona.from_dict(persona_dict)
            except sqlite3.OperationalError:
                # Fallback to old schema
                cursor.execute("""
                    SELECT name, description, traits, response_characteristics, communication_style
                    FROM personas
                    WHERE channel_name = ?
                """, (channel_name,))
                row = cursor.fetchone()
                
                if row:
                    name, description, traits_json, resp_char_json, communication_style = row
                    
                    # Parse JSON strings back to dictionaries
                    traits = json.loads(traits_json)
                    response_characteristics = json.loads(resp_char_json)
                    
                    # Handle migration from old format (categorical traits) to new format (numeric traits)
                    # If traits are in old format (nested dicts with "low"/"medium"/"high"), convert them
                    if isinstance(traits, dict) and any(isinstance(v, dict) for v in traits.values()):
                        # Old format - convert to numeric
                        personality_traits = {}
                        for category, subcomponents in traits.items():
                            for subcomponent, level in subcomponents.items():
                                if level == "low":
                                    personality_traits[subcomponent] = 25
                                elif level == "medium":
                                    personality_traits[subcomponent] = 50
                                elif level == "high":
                                    personality_traits[subcomponent] = 75
                                else:
                                    personality_traits[subcomponent] = 50
                    else:
                        # Already in new format or empty
                        personality_traits = traits if isinstance(traits, dict) and all(isinstance(v, (int, float)) for v in traits.values()) else {}
                    
                    # Create persona dictionary and convert to Persona object
                    persona_dict = {
                        "name": name,
                        "description": description,
                        "backstory": "",
                        "personality_traits": personality_traits,
                        "education_level": "undergraduate",
                        "domain_expertise": [],
                        "response_characteristics": response_characteristics,
                        "communication_style": communication_style or "standard"
                    }
                    
                    return Persona.from_dict(persona_dict)
            
            return None
            
        except Exception as e:
            logger.error(f"Error loading persona: {str(e)}")
            return None
        finally:
            cursor.close()
            conn.close()

    def save_task(self, room_name: str, task: str) -> None:
        """Save task for a room"""
        try:
            self.db.execute(
                "INSERT OR REPLACE INTO room_tasks (room_name, task) VALUES (?, ?)",
                (room_name, task)
            )
            self.db.commit()
        except Exception as e:
            logger.error(f"Error saving task: {str(e)}", exc_info=True)

    def load_task(self, room_name: str) -> Optional[str]:
        """Load task for a room"""
        try:
            result = self.db.execute(
                "SELECT task FROM room_tasks WHERE room_name = ?",
                (room_name,)
            ).fetchone()
            return result[0] if result else None
        except Exception as e:
            logger.error(f"Error loading task: {str(e)}", exc_info=True)
            return None

    def save_experiment(self, experiment_data: Dict) -> None:
        """Save experiment information
        
        Args:
            experiment_data (Dict): Dictionary containing experiment data with fields:
                - id: Experiment ID
                - form_url: URL to consent form
                - team_size: Size of each team
                - task: Task description
                - timer: Duration in minutes
                - answer_sheet_url: URL for submitting answers (optional)
                - control_survey_url: Post-survey URL for control condition (optional)
                - treatment_survey_url: Post-survey URL for treatment condition (optional)
                - start_time: Experiment start time
                - end_time: Experiment end time
        """
        with self.lock:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                cursor.execute('''
                    INSERT OR REPLACE INTO experiments (
                        id, form_url, team_size, task, timer,
                        answer_sheet_url, control_survey_url, treatment_survey_url,
                        start_time, end_time, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    experiment_data['id'],
                    experiment_data['form_url'],
                    experiment_data['team_size'],
                    experiment_data['task'],
                    experiment_data['timer'],
                    experiment_data.get('answer_sheet_url'),
                    experiment_data.get('control_survey_url'),
                    experiment_data.get('treatment_survey_url'),
                    experiment_data['start_time'],
                    experiment_data['end_time'],
                    time.time()
                ))
                conn.commit()
                logger.info(f"Saved experiment {experiment_data['id']}")
                
            except Exception as e:
                logger.error(f"Error saving experiment: {str(e)}")
                conn.rollback()
                raise
            finally:
                cursor.close()
                conn.close()
    
    def save_team(self, team_data: Dict) -> None:
        """Save team information
        
        Args:
            team_data (Dict): Dictionary containing team data with fields:
                - id: Team ID
                - experiment_id: ID of the experiment this team belongs to
                - condition: Team condition (treatment/control)
                - room_name: Name of the team's chat room
                - members: List of dictionaries with member info {email, nickname}
        """
        with self.lock:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                # Validate members data
                if 'members' not in team_data or not isinstance(team_data['members'], list):
                    raise ValueError("Team data must include 'members' as a list")
                
                cursor.execute('''
                    INSERT OR REPLACE INTO teams (
                        id, experiment_id, condition, room_name, members, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    team_data['id'],
                    team_data['experiment_id'],
                    team_data['condition'],
                    team_data['room_name'],
                    json.dumps(team_data['members']),
                    time.time()
                ))
                conn.commit()
                logger.info(f"Saved team {team_data['id']} for experiment {team_data['experiment_id']} with {len(team_data['members'])} members")
                
            except Exception as e:
                logger.error(f"Error saving team: {str(e)}")
                conn.rollback()
                raise
            finally:
                cursor.close()
                conn.close()
    
    def get_experiment(self, experiment_id: str) -> Optional[Dict]:
        """Get experiment information by ID
        
        Args:
            experiment_id (str): Experiment ID to look up
            
        Returns:
            Optional[Dict]: Experiment information if found, None otherwise
        """
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT id, form_url, team_size, task, timer,
                       answer_sheet_url, control_survey_url, treatment_survey_url,
                       start_time, end_time, created_at, status
                FROM experiments WHERE id = ?
            ''', (experiment_id,))
            
            row = cursor.fetchone()
            if row:
                return {
                    'id': row[0],
                    'form_url': row[1],
                    'team_size': row[2],
                    'task': row[3],
                    'timer': row[4],
                    'answer_sheet_url': row[5],
                    'control_survey_url': row[6],
                    'treatment_survey_url': row[7],
                    'start_time': row[8],
                    'end_time': row[9],
                    'created_at': row[10],
                    'status': row[11]
                }
            return None
            
        finally:
            cursor.close()
            conn.close()
    
    def get_experiment_teams(self, experiment_id: str) -> List[Dict]:
        """Get all teams for an experiment
        
        Args:
            experiment_id (str): Experiment ID to look up teams for
            
        Returns:
            List[Dict]: List of team information dictionaries
        """
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT id, condition, room_name, members, created_at
                FROM teams WHERE experiment_id = ?
            ''', (experiment_id,))
            
            teams = []
            for row in cursor.fetchall():
                teams.append({
                    'id': row[0],
                    'condition': row[1],
                    'room_name': row[2],
                    'members': json.loads(row[3]),
                    'created_at': row[4]
                })
            return teams
            
        finally:
            cursor.close()
            conn.close()

    def get_team(self, team_id: str) -> Optional[Dict]:
        """Get team information by ID
        
        Args:
            team_id (str): Team ID to look up
            
        Returns:
            Optional[Dict]: Team information if found, None otherwise
        """
        db_path = self._get_db_path()
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        try:
            cursor.execute('''
                SELECT id, experiment_id, condition, room_name, members, created_at
                FROM teams WHERE id = ?
            ''', (team_id,))
            
            row = cursor.fetchone()
            if row:
                return {
                    'id': row[0],
                    'experiment_id': row[1],
                    'condition': row[2],
                    'room_name': row[3],
                    'members': json.loads(row[4]),
                    'created_at': row[5]
                }
            return None
            
        finally:
            cursor.close()
            conn.close()

    def _reset_users_table(self, cursor):
        """Reset the users table with the new schema"""
        try:
            # Drop the existing users table
            cursor.execute('DROP TABLE IF EXISTS users')
            
            # Create users table with the new schema
            cursor.execute('''
            CREATE TABLE users (
                user_id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                nickname TEXT NOT NULL,
                room_id TEXT NOT NULL,
                team_id TEXT NOT NULL,
                condition TEXT NOT NULL,
                timestamp REAL NOT NULL,
                last_active REAL
            )
            ''')
            
            # Create index on room_id for users table
            cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_users_room_id ON users(room_id)
            ''')
            
            # Create index on email for users table
            cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_users_email ON users(email)
            ''')
            
            logger.info("Successfully reset users table with new schema")
            
        except Exception as e:
            logger.error(f"Error resetting users table: {str(e)}")
            raise

    def _initialize_tables(self):
        """Initialize database tables"""
        try:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # Check if users table needs to be reset
            try:
                cursor.execute("SELECT email, nickname, team_id, condition FROM users LIMIT 1")
            except sqlite3.OperationalError:
                logger.info("Detected old users table schema, resetting...")
                self._reset_users_table(cursor)
            
            # Create experiments table
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS experiments (
                id TEXT PRIMARY KEY,  -- experiment_id like "exp_timestamp"
                form_url TEXT NOT NULL,
                team_size INTEGER NOT NULL,
                task TEXT,
                timer INTEGER NOT NULL,  -- duration in minutes
                answer_sheet_url TEXT,
                control_survey_url TEXT,
                treatment_survey_url TEXT,
                start_time REAL NOT NULL,
                end_time REAL NOT NULL,
                created_at REAL NOT NULL DEFAULT (strftime('%s', 'now')),
                status TEXT DEFAULT 'active'  -- active, completed, cancelled
            )
            ''')
            
            # Create teams table
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS teams (
                id TEXT PRIMARY KEY,  -- team_id
                experiment_id TEXT NOT NULL,
                condition TEXT NOT NULL,  -- treatment or control
                room_name TEXT UNIQUE NOT NULL,  -- team_<team_id>_<experiment_id>
                members TEXT NOT NULL,  -- JSON array of {email, nickname} objects
                created_at REAL NOT NULL DEFAULT (strftime('%s', 'now')),
                FOREIGN KEY (experiment_id) REFERENCES experiments(id),
                FOREIGN KEY (room_name) REFERENCES room_tasks(room_name)
            )
            ''')
            
            # Create index on experiment_id for teams table
            cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_teams_experiment_id ON teams(experiment_id)
            ''')
            
            # Create history table first (most important)
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                channel_name TEXT NOT NULL,
                content TEXT NOT NULL,
                ts REAL NOT NULL,
                type TEXT DEFAULT 'chat',
                role TEXT DEFAULT 'user',
                nickname TEXT
            )
            ''')
            
            # Create index on channel_name for faster queries
            cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_history_channel_name ON history(channel_name)
            ''')
            
            # Create index on timestamp for faster sorting
            cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_history_ts ON history(ts)
            ''')
            
            # Create messages table with room_id column
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                content TEXT NOT NULL,
                user_id TEXT NOT NULL,
                room_id TEXT NOT NULL,
                timestamp REAL NOT NULL,
                type TEXT DEFAULT 'chat'
            )
            ''')
            
            # Create index on room_id for faster queries
            cursor.execute('''
            CREATE INDEX IF NOT EXISTS idx_messages_room_id ON messages(room_id)
            ''')
            
            # Create personas table if it doesn't exist - match table name with save_persona
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS personas (
                channel_name TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                traits TEXT,
                response_characteristics TEXT,
                communication_style TEXT,
                backstory TEXT,
                education_level TEXT,
                domain_expertise TEXT,
                created_at REAL NOT NULL,
                updated_at REAL NOT NULL
            )
            ''')
            
            # Migrate existing personas table to add new columns if they don't exist
            try:
                cursor.execute("ALTER TABLE personas ADD COLUMN backstory TEXT")
            except sqlite3.OperationalError:
                pass  # Column already exists
            
            try:
                cursor.execute("ALTER TABLE personas ADD COLUMN education_level TEXT")
            except sqlite3.OperationalError:
                pass  # Column already exists
            
            try:
                cursor.execute("ALTER TABLE personas ADD COLUMN domain_expertise TEXT")
            except sqlite3.OperationalError:
                pass  # Column already exists
            
            # Create message queue table if it doesn't exist
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS new_msg_queue (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id TEXT NOT NULL,
                channel_name TEXT NOT NULL,
                content TEXT NOT NULL,
                ts REAL NOT NULL,
                role TEXT DEFAULT 'user'
            )
            ''')
            
            # Create long-term memories table if it doesn't exist
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS long_term_memories (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                channel_name TEXT NOT NULL,
                timestamp REAL NOT NULL,
                summary TEXT,
                insights TEXT,
                key_points TEXT,
                participants TEXT,
                conversation_start REAL NOT NULL,
                conversation_end REAL NOT NULL
            )
            ''')
            
            # Create context history table if it doesn't exist
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS context_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                message_ts REAL NOT NULL,
                channel_name TEXT NOT NULL,
                user_id TEXT NOT NULL,
                message_content TEXT NOT NULL,
                context TEXT,
                long_term_memory_id INTEGER,
                response TEXT,
                response_type TEXT
            )
            ''')
            
            # Create room_tasks table if it doesn't exist
            cursor.execute('''
            CREATE TABLE IF NOT EXISTS room_tasks (
                room_name TEXT PRIMARY KEY,
                task TEXT,
                timestamp REAL DEFAULT (strftime('%s', 'now'))
            )
            ''')
            
            conn.commit()
            logger.info("Database tables initialized successfully")
            
            # Verify tables were created
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = cursor.fetchall()
            logger.info(f"Verified tables exist: {[t[0] for t in tables]}")
            
        except Exception as e:
            conn.rollback()
            logger.error(f"Error initializing database tables: {str(e)}")
            raise
        finally:
            cursor.close()
            conn.close()
            
    def _run_migrations(self, cursor):
        """Run database migrations"""
        try:
            # Check if type column exists in history table
            cursor.execute("PRAGMA table_info(history)")
            columns = cursor.fetchall()
            column_names = [col[1] for col in columns]
            
            # Add type column if it doesn't exist
            if 'type' not in column_names:
                logger.info("Adding type column to history table")
                cursor.execute('''
                ALTER TABLE history
                ADD COLUMN type TEXT DEFAULT 'chat'
                ''')
                logger.info("Successfully added type column to history table")
                
        except Exception as e:
            logger.error(f"Error running migrations: {str(e)}")
            raise

    def execute_query(self, query: str, params: tuple = None) -> None:
        """Execute a raw SQL query with optional parameters
        
        Args:
            query (str): SQL query to execute
            params (tuple, optional): Query parameters
        """
        with self.lock:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            try:
                if params:
                    cursor.execute(query, params)
                else:
                    cursor.execute(query)
                conn.commit()
                logger.info(f"Successfully executed query: {query}")
            except Exception as e:
                logger.error(f"Error executing query: {str(e)}")
                conn.rollback()
                raise
            finally:
                cursor.close()
                conn.close()

    def get_room_info(self, room_name: str) -> Optional[Dict]:
        """Get room information including experiment end time
        
        Args:
            room_name (str): Name of the room to get info for
            
        Returns:
            Optional[Dict]: Room information including end_time if found, None otherwise
        """
        try:
            db_path = self._get_db_path()
            conn = sqlite3.connect(db_path)
            cursor = conn.cursor()
            
            # First get team info from teams table
            cursor.execute('''
                SELECT experiment_id FROM teams WHERE room_name = ?
            ''', (room_name,))
            row = cursor.fetchone()
            
            if not row:
                return None
                
            experiment_id = row[0]
            
            # Then get experiment info
            cursor.execute('''
                SELECT end_time, timer FROM experiments WHERE id = ?
            ''', (experiment_id,))
            row = cursor.fetchone()
            
            if not row:
                return None
                
            return {
                'end_time': row[0],
                'duration_minutes': row[1]
            }
                
        except Exception as e:
            logger.error(f"Error getting room info for {room_name}: {str(e)}")
            return None
        finally:
            cursor.close()
            conn.close()