from flask import Blueprint, request, jsonify
from ..services.playground_service import PlaygroundService
from ..pipelines.web_pipeline import WebPipeline
from ..models.web_config import WebBotConfig
import os

playground_bp = Blueprint('playground', __name__)

# Initialize config and pipeline for playground
config = WebBotConfig(
    openai_api_key=os.getenv('OPENAI_API_KEY'),
    chatgpt_model=os.getenv('OPEN_AI_MODEL', 'gpt-4'),
    sqlite_db_name='playground.db'
)

pipeline = WebPipeline(config, room_name='playground')
playground_service = PlaygroundService(pipeline)

@playground_bp.route('/api/playground/personality', methods=['POST'])
def update_personality():
    """Update the AI personality"""
    try:
        data = request.get_json()
        preset = data.get('preset')
        if not preset:
            return jsonify({"status": "error", "message": "No preset provided"}), 400
            
        result = playground_service.update_personality(preset)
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
        
        result = playground_service.update_model_settings(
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
            result = playground_service.update_task_settings(task_objective)
        else:
            result = {"status": "success", "message": "No task objective provided"}
        return jsonify(result)
    except Exception as e:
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
        response = pipeline.process_message(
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