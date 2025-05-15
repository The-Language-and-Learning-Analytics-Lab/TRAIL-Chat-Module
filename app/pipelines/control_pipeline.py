from ..models.base import BotConfig, Message
from pipeline_base import BasePipeline
from typing import Dict, Optional

class ControlPipeline(BasePipeline):
    """
    Pipeline for control condition (no AI responses).
    """

    def _create_message(self, message_data: Dict) -> Message:
        return Message.from_dict(message_data)

    def process_message(self, message_data: Dict, user_profile_dict: Dict[str, str]) -> Optional[str]:
        # In control condition, no AI response is generated.
        return None
