from flask import Blueprint, request, jsonify
from flask_cors import CORS, cross_origin  # <-- Add cross_origin import
from ..services.playground_service import PlaygroundService
from ..pipelines.web_pipeline import WebPipeline
from ..models.web_config import WebBotConfig
import os
import logging

playground_bp = Blueprint('playground', __name__)


# Initialize config and pipeline for playground (lazy loading)
config = None
pipeline = None
playground_service = None

def get_playground_service():
    """Get or create the playground service instance"""
    global config, pipeline, playground_service
    if playground_service is None:
        config = WebBotConfig(
            openai_api_key=os.getenv('OPENAI_API_KEY'),
            chatgpt_model=os.getenv('OPEN_AI_MODEL', 'gpt-4'),
            sqlite_db_name='playground.db'
        )
        pipeline = WebPipeline(config, room_name='playground')
        playground_service = PlaygroundService(pipeline)
    return playground_service

# Configure logging
logger = logging.getLogger("playground")
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)

# ANSI colors for logging
CYAN = "\033[96m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
RESET = "\033[0m"

def log_config_request(data):
    logger.info(f"{CYAN}--- PATCH /api/playground/config ---{RESET}")
    logger.info(f"{YELLOW}Received config data:{RESET}\n{GREEN}{data}{RESET}")

@playground_bp.route('/api/playground/personality', methods=['POST'])
def update_personality():
    """Update the AI personality"""
    try:
        data = request.get_json()
        preset = data.get('preset')
        if not preset:
            return jsonify({"status": "error", "message": "No preset provided"}), 400
            
        service = get_playground_service()
        result = service.update_personality(preset)
        return jsonify(result)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@playground_bp.route('/api/playground/settings', methods=['POST'])
def update_settings():
    """Update model settings"""
    try:
        data = request.get_json()
        temperature = float(data.get('temperature', 0.7))
        response_length = int(data.get('response_length', 256))
        base_prompt = data.get('base_prompt', '')
        
        service = get_playground_service()
        result = service.update_model_settings(
            temperature=temperature,
            response_length=response_length,
            base_prompt=base_prompt
        )
        return jsonify(result)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500

@playground_bp.route('/api/playground/task', methods=['POST'])
def update_task():
    """Update task"""
    try:
        data = request.get_json()
        task_objective = data.get('task_objective')
        if task_objective:
            service = get_playground_service()
            result = service.update_task_settings(task_objective)
        else:
            result = {"status": "success", "message": "No task objective provided"}
        return jsonify(result)
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@playground_bp.route('/api/playground/config', methods=['PATCH'])
def patch_config():
    """Update playground configuration for model, personality, and task"""
    try:
        data = request.get_json()
        log_config_request(data)
        
        logger.info(f"{CYAN}Processing configuration update...{RESET}")

        model_config = data.get('modelConfig', {})
        personality_config = data.get('personalityConfig', {})
        task_config = data.get('taskConfig', {})
        
        logger.info(f"{YELLOW}Model Config:{RESET} {model_config}")
        logger.info(f"{YELLOW}Personality Config:{RESET} {personality_config}")
        logger.info(f"{YELLOW}Task Config:{RESET} {task_config}")

        service = get_playground_service()
        
        # Update model settings
        service.update_model_settings(
            chatgpt_model=model_config.get('chatgptModel', 'gpt-4'),
            temperature=model_config.get('temperature', 0.7),
            response_length=model_config.get('maxTokens', 256),
            base_prompt=model_config.get('basePrompt', ''),
        )

        # Update personality (handle custom traits, tone, verbosity)
        preset = personality_config.get('preset')

        if preset == 'custom':
            traits = personality_config.get('individual_traits', {})
            tone = personality_config.get('tone', 'Neutral')
            verbosity = personality_config.get('verbosity', 'Brief')
            service.update_personality(traits, tone, verbosity)
        else:
            preset_traits = service.PRESET_TO_TRAITS.get(preset, 'inclusive')
            service.update_personality(preset_traits)

        # Update task
        task_objective = task_config.get('description')
        if task_objective:
            logger.info(f"{CYAN}Updating task objective: {task_objective}{RESET}")
            service.update_task_settings(task_objective)

        logger.info(f"{GREEN}Configuration update completed successfully!{RESET}")
        return jsonify({"status": "success", "message": "Configuration updated"})
    except Exception as e:
        logger.error(f"\033[91mError in /api/playground/config: {e}\033[0m")
        return jsonify({"status": "error", "message": str(e)}), 500

@playground_bp.route('/api/playground/chat', methods=['POST'])
def chat():
    """Handle chat messages"""
    try:
        data = request.get_json()
        message = data.get('text')
        if not message:
            return jsonify({"status": "error", "message": "No message provided"}), 400
            
        # Process message through pipeline
        service = get_playground_service()
        response = service.pipeline.process_message(
            message_data={
                'text': message,
                'room_id': 'playground'
            },
            user_profile_dict={
                'user_id': 'playground_user',
                'name': 'User',
                'room_id': 'playground'
            }
        )
        
        return jsonify({
            "status": "success",
            "response": response
        })
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500