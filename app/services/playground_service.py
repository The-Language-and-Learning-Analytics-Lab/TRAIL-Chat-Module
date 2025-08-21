from typing import Dict, Optional
from ..models.personality_models import Personality
from ..services.personality import personality_to_behavior, generate_name_and_summary, get_tone_prompt, get_verbosity_prompt
from ..pipelines.web_pipeline import WebPipeline
from ..models.web_config import WebBotConfig
import os
import logging

logger = logging.getLogger("playground_service")
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"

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

    def update_personality(self, traits: Dict, tone: Optional[str] = None, verbosity: Optional[str] = None) -> Dict:
        logger.info(f"{CYAN}Updating personality...{RESET}")
        logger.info(f"{YELLOW}Traits:{RESET} {traits}")
        logger.info(f"{YELLOW}Tone:{RESET} {tone} | {YELLOW}Verbosity:{RESET} {verbosity}")
        
        """Update the pipeline's personality based on user-supplied traits, tone, and verbosity."""
        behaviors = personality_to_behavior(traits)
        name_summary = generate_name_and_summary(traits, behaviors)

        tone_prompt = get_tone_prompt(tone)
        verbosity_prompt = get_verbosity_prompt(verbosity)

        # You can store these in the Personality object, or use them to build a prompt
        personality = Personality(
            name=name_summary["name"],
            description=name_summary["summary"],
            traits=behaviors,
            communication_style="standard",
            response_characteristics={
                "tone_prompt": tone_prompt,
                "verbosity_prompt": verbosity_prompt
            }
        )

        # Update pipeline's personality
        self.pipeline.personality = personality
        self.pipeline.action_manager.personality = personality
        self.pipeline.response_generator.personality = personality

        return {"status": "success", "personality": personality.__dict__}

    def update_model_settings(self, chatgpt_model: str, temperature: float, response_length: int, base_prompt: str) -> Dict:
        logger.info(f"{CYAN}Updating model settings...{RESET}")
        logger.info(f"{YELLOW}Model:{RESET} {chatgpt_model}, {YELLOW}Temperature:{RESET} {temperature}, {YELLOW}Response Length:{RESET} {response_length}, {YELLOW}Base Prompt:{RESET} {base_prompt}")
        
        """Update model settings in the pipeline"""
        try:
            # Update response generator settings directly
            self.pipeline.response_generator.update_settings(
                temperature=temperature,
                max_tokens=response_length,
                base_prompt=base_prompt,
                chatgpt_model=chatgpt_model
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
        logger.info(f"{CYAN}Updating task objective...{RESET} {GREEN}{task_objective}{RESET}")
        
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
