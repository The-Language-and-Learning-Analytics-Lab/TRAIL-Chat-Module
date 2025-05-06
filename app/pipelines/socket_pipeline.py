import re
import socket
import time
import os
import logging
from typing import Dict

from ..extensions import db
from flask import current_app

from app.models.web_config import WebBotConfig
from app.models.custom_ai import CustomAI
from app.models.task import Task
from app.models.team_assignment import TeamAssignment

from ..models.models import Message
from ..services.database_manager import DatabaseManager
from ..services.personality import personality_to_behavior, generate_random_persona
from ..pipelines.pipeline_base import BasePipeline
from ..services.memory_manager import MemoryManager
from ..services.action_manager import ActionManager
from ..services.response_generator import ResponseGenerator

logger = logging.getLogger(__name__)

class SocketPipeline(BasePipeline):
    def __init__(self, room_code: str):
        """
        room_code is expected to be of the form 'task{task_id}_team{team_number}'
        """
        self.room_code = room_code

        m = re.match(r"task(\d+)_team(\d+)", room_code)
        if not m:
            raise ValueError(f"Invalid room code: {room_code}")
        task_id = int(m.group(1))
        team_number = int(m.group(2))

        assignment = (
            db.session.query(TeamAssignment)
            .filter_by(task_id=task_id, team_number=team_number)
            .first()
        )
        if not assignment:
            raise LookupError(f"No TeamAssignment found for {room_code}")
        self.team_assignment = assignment

        self.task: Task = assignment.task

        self.custom_ai: CustomAI = self.task.ai_selection

        if self.custom_ai:
            self.personality = self.custom_ai.to_personality()
        else:
            self.personality = generate_random_persona()

        self.config = WebBotConfig(os.getenv("OPENAI_API_KEY"))
        self.db_manager = DatabaseManager(self.config)
        self.memory_manager   = MemoryManager(self.db_manager)
        self.action_manager   = ActionManager(self.config, self.personality)
        self.response_generator = ResponseGenerator(self.config, self.personality, self.task)

        logger.info(
            f"SocketPipeline initialized for room {room_code} "
            f"with task {self.task.id} and AI {getattr(self.custom_ai, 'id', None)}"
        )

    def _create_message(self, message_data: Dict) -> Message:
        """
        Satisfy BasePipeline's abstract hook.
        Turns a raw payload into a Message model.
        """
        return Message(
            user_id      = message_data.get("user_id", "assistant" if message_data.get("role") == "assistant" else None),
            channel_name = message_data.get("channel_name", self.room_code),
            content      = message_data["content"],
            ts           = message_data.get("ts", time.time()),
            role         = message_data.get("role", "user"),
            type         = message_data.get("type", "chat"),
        )

    def process_message(self, message: Message, user_profile: dict) -> str:
        """
        Now uses DatabaseManager instead of db.session directly.
        """
        self.db_manager.save_message(message)

        self.memory_manager.add_message(message, user_profile)
        context = self.memory_manager.get_context(self.room_code)

        if not self.action_manager.should_respond(context, message):
            return ""

        response_text = self.response_generator.generate_response(context, message)
        if not response_text:
            return ""

        response_msg = Message(
            user_id      = "assistant",
            channel_name = self.room_code,
            content      = response_text,
            ts           = time.time(),
            role         = "assistant"
        )
        self.db_manager.save_message(response_msg)

        self.memory_manager.add_message(response_msg, user_profile)

        return response_text

    @staticmethod
    def _get_local_ip():
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("8.8.8.8", 80))
            ip = s.getsockname()[0]
            s.close()
            return ip
        except Exception:
            return "unknown"