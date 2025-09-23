import os
import sqlite3
import logging
from typing import Dict, List, Optional, Any
from pathlib import Path

logger = logging.getLogger(__name__)

class SimulationDatabase:
    """
    A dedicated database for simulation data that's separate from the main app database.
    This ensures simulation runs don't interfere with real application data.
    """
    
    def __init__(self, db_path: str = "simulation/simulation.db"):
        """Initialize the simulation database"""
        self.db_path = db_path
        
        # Ensure the directory exists
        os.makedirs(os.path.dirname(db_path), exist_ok=True)
        
        # Initialize the database
        self._init_database()
        
        logger.info(f"Simulation database initialized at: {self.db_path}")
    
    def _init_database(self):
        """Initialize database tables for simulation data"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Create simulation runs table
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS simulation_runs (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        run_id TEXT UNIQUE NOT NULL,
                        room_name TEXT NOT NULL,
                        personality_name TEXT,
                        task_description TEXT,
                        start_time REAL NOT NULL,
                        end_time REAL,
                        total_messages INTEGER DEFAULT 0,
                        ai_responses INTEGER DEFAULT 0,
                        ai_response_rate REAL DEFAULT 0.0,
                        conversation_duration REAL DEFAULT 0.0,
                        status TEXT DEFAULT 'running',
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                ''')
                
                # Create simulation messages table
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS simulation_messages (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        run_id TEXT NOT NULL,
                        message_index INTEGER NOT NULL,
                        timestamp REAL NOT NULL,
                        user_id TEXT NOT NULL,
                        user_name TEXT NOT NULL,
                        content TEXT NOT NULL,
                        role TEXT NOT NULL,
                        is_ai_response BOOLEAN DEFAULT FALSE,
                        response_to_message_id INTEGER,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (run_id) REFERENCES simulation_runs (run_id)
                    )
                ''')
                
                # Create simulation context table (for storing conversation context)
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS simulation_context (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        run_id TEXT NOT NULL,
                        message_index INTEGER NOT NULL,
                        context_data TEXT NOT NULL,
                        ai_decision TEXT,
                        ai_decision_reason TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (run_id) REFERENCES simulation_runs (run_id)
                    )
                ''')
                
                # Create simulation responses table (for storing AI responses)
                cursor.execute('''
                    CREATE TABLE IF NOT EXISTS simulation_responses (
                        id INTEGER PRIMARY KEY AUTOINCREMENT,
                        run_id TEXT NOT NULL,
                        message_index INTEGER NOT NULL,
                        response_content TEXT NOT NULL,
                        response_time REAL NOT NULL,
                        context_used TEXT,
                        personality_traits TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        FOREIGN KEY (run_id) REFERENCES simulation_runs (run_id)
                    )
                ''')
                
                # Create indexes for better performance
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_simulation_runs_room_name ON simulation_runs (room_name)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_simulation_runs_status ON simulation_runs (status)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_simulation_messages_run_id ON simulation_messages (run_id)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_simulation_messages_timestamp ON simulation_messages (timestamp)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_simulation_context_run_id ON simulation_context (run_id)')
                cursor.execute('CREATE INDEX IF NOT EXISTS idx_simulation_responses_run_id ON simulation_responses (run_id)')
                
                conn.commit()
                logger.info("Simulation database tables initialized successfully")
                
        except Exception as e:
            logger.error(f"Error initializing simulation database: {str(e)}")
            raise
    
    def create_simulation_run(self, run_id: str, room_name: str, personality_name: str = None, 
                            task_description: str = None) -> bool:
        """Create a new simulation run record"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO simulation_runs 
                    (run_id, room_name, personality_name, task_description, start_time, status)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (run_id, room_name, personality_name, task_description, 
                      time.time(), 'running'))
                
                conn.commit()
                logger.info(f"Created simulation run: {run_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error creating simulation run: {str(e)}")
            return False
    
    def update_simulation_run(self, run_id: str, **kwargs) -> bool:
        """Update simulation run with completion data"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Build update query dynamically
                set_clauses = []
                values = []
                
                for key, value in kwargs.items():
                    if key in ['end_time', 'total_messages', 'ai_responses', 
                              'ai_response_rate', 'conversation_duration', 'status']:
                        set_clauses.append(f"{key} = ?")
                        values.append(value)
                
                if set_clauses:
                    values.append(run_id)
                    query = f"UPDATE simulation_runs SET {', '.join(set_clauses)} WHERE run_id = ?"
                    cursor.execute(query, values)
                    conn.commit()
                    logger.info(f"Updated simulation run: {run_id}")
                    return True
                
        except Exception as e:
            logger.error(f"Error updating simulation run: {str(e)}")
            return False
    
    def add_simulation_message(self, run_id: str, message_index: int, timestamp: float,
                              user_id: str, user_name: str, content: str, role: str,
                              is_ai_response: bool = False, response_to_message_id: int = None) -> bool:
        """Add a message to the simulation"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO simulation_messages 
                    (run_id, message_index, timestamp, user_id, user_name, content, role, is_ai_response, response_to_message_id)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (run_id, message_index, timestamp, user_id, user_name, content, role, 
                      is_ai_response, response_to_message_id))
                
                conn.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error adding simulation message: {str(e)}")
            return False
    
    def add_simulation_context(self, run_id: str, message_index: int, context_data: str,
                              ai_decision: str = None, ai_decision_reason: str = None) -> bool:
        """Add context data for a message"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO simulation_context 
                    (run_id, message_index, context_data, ai_decision, ai_decision_reason)
                    VALUES (?, ?, ?, ?, ?)
                ''', (run_id, message_index, context_data, ai_decision, ai_decision_reason))
                
                conn.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error adding simulation context: {str(e)}")
            return False
    
    def add_simulation_response(self, run_id: str, message_index: int, response_content: str,
                               response_time: float, context_used: str = None, 
                               personality_traits: str = None) -> bool:
        """Add an AI response to the simulation"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    INSERT INTO simulation_responses 
                    (run_id, message_index, response_content, response_time, context_used, personality_traits)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (run_id, message_index, response_content, response_time, context_used, personality_traits))
                
                conn.commit()
                return True
                
        except Exception as e:
            logger.error(f"Error adding simulation response: {str(e)}")
            return False
    
    def get_simulation_run(self, run_id: str) -> Optional[Dict]:
        """Get simulation run details"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT * FROM simulation_runs WHERE run_id = ?
                ''', (run_id,))
                
                row = cursor.fetchone()
                if row:
                    columns = [description[0] for description in cursor.description]
                    return dict(zip(columns, row))
                
        except Exception as e:
            logger.error(f"Error getting simulation run: {str(e)}")
        
        return None
    
    def get_simulation_messages(self, run_id: str) -> List[Dict]:
        """Get all messages for a simulation run"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT * FROM simulation_messages 
                    WHERE run_id = ? 
                    ORDER BY message_index, timestamp
                ''', (run_id,))
                
                rows = cursor.fetchall()
                columns = [description[0] for description in cursor.description]
                return [dict(zip(columns, row)) for row in rows]
                
        except Exception as e:
            logger.error(f"Error getting simulation messages: {str(e)}")
            return []
    
    def get_simulation_contexts(self, run_id: str) -> List[Dict]:
        """Get all context data for a simulation run"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT * FROM simulation_context 
                    WHERE run_id = ? 
                    ORDER BY message_index
                ''', (run_id,))
                
                rows = cursor.fetchall()
                columns = [description[0] for description in cursor.description]
                return [dict(zip(columns, row)) for row in rows]
                
        except Exception as e:
            logger.error(f"Error getting simulation contexts: {str(e)}")
            return []
    
    def get_simulation_responses(self, run_id: str) -> List[Dict]:
        """Get all AI responses for a simulation run"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                cursor.execute('''
                    SELECT * FROM simulation_responses 
                    WHERE run_id = ? 
                    ORDER BY message_index
                ''', (run_id,))
                
                rows = cursor.fetchall()
                columns = [description[0] for description in cursor.description]
                return [dict(zip(columns, row)) for row in rows]
                
        except Exception as e:
            logger.error(f"Error getting simulation responses: {str(e)}")
            return []
    
    def list_simulation_runs(self, room_name: str = None, status: str = None) -> List[Dict]:
        """List simulation runs with optional filtering"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                query = "SELECT * FROM simulation_runs WHERE 1=1"
                params = []
                
                if room_name:
                    query += " AND room_name = ?"
                    params.append(room_name)
                
                if status:
                    query += " AND status = ?"
                    params.append(status)
                
                query += " ORDER BY created_at DESC"
                
                cursor.execute(query, params)
                rows = cursor.fetchall()
                columns = [description[0] for description in cursor.description]
                return [dict(zip(columns, row)) for row in rows]
                
        except Exception as e:
            logger.error(f"Error listing simulation runs: {str(e)}")
            return []
    
    def delete_simulation_run(self, run_id: str) -> bool:
        """Delete a simulation run and all associated data"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                # Delete in order due to foreign key constraints
                cursor.execute('DELETE FROM simulation_responses WHERE run_id = ?', (run_id,))
                cursor.execute('DELETE FROM simulation_context WHERE run_id = ?', (run_id,))
                cursor.execute('DELETE FROM simulation_messages WHERE run_id = ?', (run_id,))
                cursor.execute('DELETE FROM simulation_runs WHERE run_id = ?', (run_id,))
                
                conn.commit()
                logger.info(f"Deleted simulation run: {run_id}")
                return True
                
        except Exception as e:
            logger.error(f"Error deleting simulation run: {str(e)}")
            return False
    
    def get_database_stats(self) -> Dict:
        """Get database statistics"""
        try:
            with sqlite3.connect(self.db_path) as conn:
                cursor = conn.cursor()
                
                stats = {}
                
                # Count records in each table
                tables = ['simulation_runs', 'simulation_messages', 'simulation_context', 'simulation_responses']
                for table in tables:
                    cursor.execute(f'SELECT COUNT(*) FROM {table}')
                    stats[f'{table}_count'] = cursor.fetchone()[0]
                
                # Get database file size
                stats['database_size_mb'] = os.path.getsize(self.db_path) / (1024 * 1024)
                
                return stats
                
        except Exception as e:
            logger.error(f"Error getting database stats: {str(e)}")
            return {}

# Import time for the create_simulation_run method
import time
