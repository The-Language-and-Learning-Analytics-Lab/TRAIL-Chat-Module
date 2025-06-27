from typing import Dict, Optional
from ..models.personality_models import Personality
from ..services.personality import personality_to_behavior, generate_name_and_summary
from ..pipelines.web_pipeline import WebPipeline
from ..models.web_config import WebBotConfig
import os

class PlaygroundService:
    """Service to handle playground-specific functionality"""
    
    PRESET_TO_TRAITS = {
        "inclusive": {
            "emotional_stability": {"adjustment": "high", "self_esteem": "medium"},
            "extraversion": {
                "dominance": "medium",
                "affiliation": "high",
                "social_perceptiveness": "high",
                "expressivity": "medium"
            },
            "openness": {"flexibility": "high"},
            "agreeableness": {"trust": "high", "cooperation": "high"},
            "conscientiousness": {"dependability": "medium", "achievement": "medium"}
        },
        "collaborative": {
            "emotional_stability": {"adjustment": "medium", "self_esteem": "medium"},
            "extraversion": {
                "dominance": "medium",
                "affiliation": "high",
                "social_perceptiveness": "high",
                "expressivity": "medium"
            },
            "openness": {"flexibility": "medium"},
            "agreeableness": {"trust": "high", "cooperation": "high"},
            "conscientiousness": {"dependability": "high", "achievement": "medium"}
        },
        "toxic": {
            "emotional_stability": {"adjustment": "low", "self_esteem": "low"},
            "extraversion": {
                "dominance": "high",
                "affiliation": "low",
                "social_perceptiveness": "low",
                "expressivity": "high"
            },
            "openness": {"flexibility": "low"},
            "agreeableness": {"trust": "low", "cooperation": "low"},
            "conscientiousness": {"dependability": "low", "achievement": "low"}
        },
        "leader": {
            "emotional_stability": {"adjustment": "high", "self_esteem": "high"},
            "extraversion": {
                "dominance": "high",
                "affiliation": "medium",
                "social_perceptiveness": "high",
                "expressivity": "high"
            },
            "openness": {"flexibility": "medium"},
            "agreeableness": {"trust": "medium", "cooperation": "medium"},
            "conscientiousness": {"dependability": "high", "achievement": "high"}
        },
        "creative": {
            "emotional_stability": {"adjustment": "medium", "self_esteem": "medium"},
            "extraversion": {
                "dominance": "medium",
                "affiliation": "medium",
                "social_perceptiveness": "medium",
                "expressivity": "high"
            },
            "openness": {"flexibility": "high"},
            "agreeableness": {"trust": "medium", "cooperation": "medium"},
            "conscientiousness": {"dependability": "medium", "achievement": "medium"}
        },
        "passive": {
            "emotional_stability": {"adjustment": "medium", "self_esteem": "low"},
            "extraversion": {
                "dominance": "low",
                "affiliation": "low",
                "social_perceptiveness": "medium",
                "expressivity": "low"
            },
            "openness": {"flexibility": "low"},
            "agreeableness": {"trust": "medium", "cooperation": "high"},
            "conscientiousness": {"dependability": "medium", "achievement": "low"}
        }
    }

    def __init__(self, pipeline: WebPipeline):
        self.pipeline = pipeline

    def update_personality(self, preset: str) -> Dict:
        """Update the pipeline's personality based on preset"""
        if preset not in self.PRESET_TO_TRAITS:
            raise ValueError(f"Invalid preset: {preset}")

        traits = self.PRESET_TO_TRAITS[preset]
        behaviors = personality_to_behavior(traits)
        name_summary = generate_name_and_summary(traits, behaviors)

        personality = Personality(
            name=name_summary["name"],
            description=name_summary["summary"],
            traits=traits,
            communication_style={},
            response_characteristics={"response_length": "medium"}
        )

        # Update pipeline's personality
        self.pipeline.personality = personality
        self.pipeline.action_manager.personality = personality
        self.pipeline.response_generator.personality = personality

        return {"status": "success", "personality": personality.to_dict()}

    def update_model_settings(self, temperature: float, response_length: int, base_prompt: str) -> Dict:
        """Update model settings in the pipeline"""
        try:
            # Update response generator settings directly
            self.pipeline.response_generator.update_settings(
                temperature=temperature,
                max_tokens=response_length,
                base_prompt=base_prompt
            )

            return {
                "status": "success",
                "settings": {
                    "temperature": temperature,
                    "response_length": response_length,
                    "base_prompt": base_prompt
                }
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}

    def update_task_settings(self, task_objective: str) -> Dict:
        """Update task settings in the pipeline"""
        try:
            self.pipeline.task = task_objective
            self.pipeline.response_generator.task = task_objective
            
            return {
                "status": "success",
                "task_objective": task_objective
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
    