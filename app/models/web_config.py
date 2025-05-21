from dataclasses import dataclass
from typing import Dict, Optional
import os
from pathlib import Path

@dataclass
class WebBotConfig:
    openai_api_key: str
    chatgpt_model: str = "gpt-4"
    sqlite_db_name: str = "chat_history.db"
    db_manager = None  # Initialize as None
    
    @classmethod
    def from_env(cls, env_dict):
        """Create config from environment variables"""
        return cls(
            openai_api_key=env_dict.get('OPENAI_API_KEY', ''),
            chatgpt_model=env_dict.get('OPEN_AI_MODEL', 'gpt-4'),
            sqlite_db_name=env_dict.get('SQLITE_DB_NAME', 'chat_history.db')
        )

    def __post_init__(self):
        """Initialize database manager after config is created"""
        if self.db_manager is None:
            from ..services.database_manager import DatabaseManager
            self.db_manager = DatabaseManager(self)
        return self 