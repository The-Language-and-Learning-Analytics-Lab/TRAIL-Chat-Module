import re
import socket
import time
from typing import Dict
import logging
from flask import current_app
from ..extensions import db
import os
from app.models.web_config import WebBotConfig
from app.models.custom_ai import CustomAI
from app.models.task import Task
from app.models.team_assignment import TeamAssignment
from ..models.models import Message
from ..services.personality import personality_to_behavior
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

        # 1) Parse out task_id and team_number
        m = re.match(r"task(\d+)_team(\d+)", room_code)
        if not m:
            raise ValueError(f"Invalid room code: {room_code}")
        task_id = int(m.group(1))
        team_number = int(m.group(2))

        # 2) Load TeamAssignment
        assignment = (
            db.session.query(TeamAssignment)
            .filter_by(task_id=task_id, team_number=team_number)
            .first()
        )
        if not assignment:
            raise LookupError(f"No TeamAssignment found for {room_code}")
        self.team_assignment = assignment

        # 3) Load Task
        self.task: Task = assignment.task

        # 4) Load CustomAI if any
        self.custom_ai: CustomAI = self.task.ai_selection  # may be None

        # 5) Build a Personality object from the CustomAI
        if self.custom_ai:
            self.personality = personality_to_behavior(self.custom_ai)
        else:
            # fallback to default or random
            from ..services.personality import generate_random_persona
            self.personality = generate_random_persona()

        # 6) Initialize config, memory, action, generator
        self.config = WebBotConfig(os.getenv("OPENAI_API_KEY"))  # or wrap into a WebBotConfig if you have one
        self.memory_manager = MemoryManager(db.session)
        self.action_manager = ActionManager(self.config, self.personality)
        self.response_generator = ResponseGenerator(self.config, self.personality, self.task)

        logger.info(f"SocketPipeline initialized for room {room_code} with task {self.task.id} "
                    f"and AI {getattr(self.custom_ai, 'id', None)}")
        
    def _create_message(self, message_data: Dict) -> Message:
        """
        Satisfy BasePipeline’s abstract hook.
        Turns a raw payload into a Message model.
        """
        # pick fields out of message_data (whatever shape you’re passing around)
        return Message(
            user_id      = message_data.get("user_id",     "assistant" if message_data.get("role")=="assistant" else None),
            channel_name = message_data.get("channel_name", self.room_code),
            content      = message_data["content"],
            ts           = message_data.get("ts",          time.time()),
            role         = message_data.get("role",        "user"),
            type         = message_data.get("type",        "chat"),
        )

    def process_message(self, message: Message, user_profile: dict) -> str:
        """
        Exactly the same as WebPipeline.process_message but simplified to
        write directly to db.session instead of a DatabaseManager wrapper.
        """
        # Save incoming message
        db.session.add(message)
        db.session.commit()

        # Add to memory and fetch context
        self.memory_manager.add_message(message, user_profile)
        context = self.memory_manager.get_context(self.room_code)

        # Decide whether to respond
        if not self.action_manager.should_respond(context, message):
            return ""

        # Generate
        response_text = self.response_generator.generate_response(context, message)
        if not response_text:
            return ""

        # Save assistant message
        response_msg = Message(
            user_id="assistant",
            channel_name=self.room_code,
            content=response_text,
            ts=time.time(),
            role="assistant"
        )
        db.session.add(response_msg)
        db.session.commit()

        # Add assistant message to memory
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