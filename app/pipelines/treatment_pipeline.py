from ..models.base import BotConfig, Message
from ..pipelines.base_pipeline import BasePipeline
from typing import Dict, Optional

class TreatmentPipeline(BasePipeline):
    """
    Pipeline for treatment condition (uses AI responses).
    """

    def _create_message(self, message_data: Dict) -> Message:
        return Message.from_dict(message_data)

    def process_message(self, message_data: Dict, user_profile_dict: Dict[str, str]) -> Optional[str]:
        message = self._create_message(message_data)
        context = self.memory_manager.get_context(message.channel_name)
        response = self._generate_response(context, message)
        if response:
            self._save_response(response, message, user_profile_dict)
        return response
