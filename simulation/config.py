"""
Configuration file for the conversation simulation system.

This file contains predefined configurations for different simulation scenarios,
personalities, and tasks that can be used with the SimulationPipeline.
"""

import os
from typing import Dict, Any

# Default OpenAI configuration
DEFAULT_OPENAI_CONFIG = {
    'OPENAI_API_KEY': os.getenv('OPENAI_API_KEY', ''),
    'OPEN_AI_MODEL': os.getenv('OPEN_AI_MODEL', 'gpt-4'),
    'SQLITE_DB_NAME': 'simulation_chat.db'
}

# Predefined personality configurations
PERSONALITIES = {
    'collaborative_teammate': {
        'name': 'Collaborative Teammate',
        'description': 'A supportive and cooperative team member who builds on others\' ideas',
        'traits': {
            'assertiveness': 0.6,
            'empathy': 0.8,
            'analytical': 0.7,
            'adaptability': 0.8,
            'directness': 0.6,
            'verbosity': 0.4,
            'formality': 0.3,
            'question_frequency': 0.6,
            'agreement_tendency': 0.7,
            'initiative_taking': 0.6
        }
    },
    
    'analytical_leader': {
        'name': 'Analytical Leader',
        'description': 'A logical and systematic thinker who provides structured guidance',
        'traits': {
            'assertiveness': 0.8,
            'empathy': 0.5,
            'analytical': 0.9,
            'adaptability': 0.6,
            'directness': 0.8,
            'verbosity': 0.7,
            'formality': 0.6,
            'question_frequency': 0.8,
            'agreement_tendency': 0.4,
            'initiative_taking': 0.9
        }
    },
    
    'supportive_facilitator': {
        'name': 'Supportive Facilitator',
        'description': 'A patient and encouraging team member who helps others contribute',
        'traits': {
            'assertiveness': 0.4,
            'empathy': 0.9,
            'analytical': 0.5,
            'adaptability': 0.9,
            'directness': 0.3,
            'verbosity': 0.6,
            'formality': 0.2,
            'question_frequency': 0.8,
            'agreement_tendency': 0.8,
            'initiative_taking': 0.3
        }
    },
    
    'creative_innovator': {
        'name': 'Creative Innovator',
        'description': 'An imaginative and out-of-the-box thinker who generates new ideas',
        'traits': {
            'assertiveness': 0.7,
            'empathy': 0.6,
            'analytical': 0.4,
            'adaptability': 0.9,
            'directness': 0.7,
            'verbosity': 0.8,
            'formality': 0.2,
            'question_frequency': 0.5,
            'agreement_tendency': 0.3,
            'initiative_taking': 0.9
        }
    }
}

# Predefined task configurations
TASKS = {
    'team_brainstorming': {
        'name': 'Team Brainstorming',
        'description': 'You are participating in a team brainstorming session. Your role is to:\n'
                      '- Generate creative and innovative ideas\n'
                      '- Build on and improve others\' suggestions\n'
                      '- Ask clarifying questions when needed\n'
                      '- Encourage participation from all team members\n'
                      '- Help organize and structure the discussion'
    },
    
    'project_planning': {
        'name': 'Project Planning',
        'description': 'You are helping a team plan a project. Your role is to:\n'
                      '- Ask clarifying questions about requirements and constraints\n'
                      '- Suggest logical project structures and timelines\n'
                      '- Identify potential risks and mitigation strategies\n'
                      '- Help break down complex tasks into manageable components\n'
                      '- Ensure all team members\' perspectives are considered'
    },
    
    'problem_solving': {
        'name': 'Problem Solving',
        'description': 'You are helping a team solve a complex problem. Your role is to:\n'
                      '- Analyze the problem systematically\n'
                      '- Ask probing questions to understand the root cause\n'
                      '- Suggest multiple solution approaches\n'
                      '- Help evaluate the pros and cons of different options\n'
                      '- Guide the team toward consensus on the best solution'
    },
    
    'decision_making': {
        'name': 'Decision Making',
        'description': 'You are facilitating a team decision-making process. Your role is to:\n'
                      '- Help clarify the decision criteria and options\n'
                      '- Ask questions to ensure all perspectives are considered\n'
                      '- Suggest frameworks for evaluating alternatives\n'
                      '- Help identify potential biases or blind spots\n'
                      '- Guide the team toward a well-reasoned decision'
    }
}

# Simulation scenarios
SIMULATION_SCENARIOS = {
    'basic_conversation': {
        'name': 'Basic Conversation',
        'description': 'Simple conversation with AI responding to every user message',
        'ai_insertion_points': None,  # AI responds to all user messages
        'personality': 'collaborative_teammate',
        'task': 'team_brainstorming'
    },
    
    'selective_responses': {
        'name': 'Selective Responses',
        'description': 'AI responds only to specific messages (every 3rd user message)',
        'ai_insertion_points': [2, 5, 8, 11],  # Example indices
        'personality': 'analytical_leader',
        'task': 'project_planning'
    },
    
    'supportive_facilitation': {
        'name': 'Supportive Facilitation',
        'description': 'AI acts as a supportive facilitator, responding to encourage participation',
        'ai_insertion_points': None,  # AI responds to all user messages
        'personality': 'supportive_facilitator',
        'task': 'team_brainstorming'
    },
    
    'creative_collaboration': {
        'name': 'Creative Collaboration',
        'description': 'AI focuses on creative input and building on ideas',
        'ai_insertion_points': None,  # AI responds to all user messages
        'personality': 'creative_innovator',
        'task': 'team_brainstorming'
    }
}

def get_personality_config(personality_name: str) -> Dict[str, Any]:
    """Get personality configuration by name"""
    return PERSONALITIES.get(personality_name, PERSONALITIES['collaborative_teammate'])

def get_task_config(task_name: str) -> Dict[str, Any]:
    """Get task configuration by name"""
    return TASKS.get(task_name, TASKS['team_brainstorming'])

def get_scenario_config(scenario_name: str) -> Dict[str, Any]:
    """Get simulation scenario configuration by name"""
    return SIMULATION_SCENARIOS.get(scenario_name, SIMULATION_SCENARIOS['basic_conversation'])

def list_available_configs() -> None:
    """Print all available configurations"""
    print("Available Personalities:")
    for key, config in PERSONALITIES.items():
        print(f"  {key}: {config['name']} - {config['description']}")
    
    print("\nAvailable Tasks:")
    for key, config in TASKS.items():
        print(f"  {key}: {config['name']}")
        print(f"    {config['description']}")
    
    print("\nAvailable Scenarios:")
    for key, config in SIMULATION_SCENARIOS.items():
        print(f"  {key}: {config['name']} - {config['description']}")
        print(f"    Personality: {config['personality']}")
        print(f"    Task: {config['task']}")

if __name__ == "__main__":
    list_available_configs()
