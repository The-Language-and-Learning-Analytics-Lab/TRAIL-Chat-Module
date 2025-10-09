import os
import logging
from typing import Dict, Optional, Union
from openai import OpenAI
from ..models.personality_models import (
    Personality, EmotionalStability, Extraversion,
    Openness, Agreeableness, Conscientiousness
)
import random

logger = logging.getLogger(__name__)


tone_templates = {
    "Neutral": "Respond in a neutral and factual manner.",
    "Formal": "Use professional and formal language.",
    "Casual": "Be friendly and informal, like you're chatting with a teammate.",
    "Encouraging": "Be positive, supportive, and motivating.",
    "Direct": "Be straightforward and to the point.",
    "Witty": "Use a clever, playful tone with light humor."
}

verbosity_templates = {
    "Brief": "Keep your response short and concise (1–2 sentences).",
    "Compact": "Provide a short but meaningful explanation if needed.",
    "Detailed": "Offer a complete and structured explanation with key insights.",
    "Verbose": "Give an in-depth explanation with full context and examples where relevant."
}

def get_tone_prompt(tone: str) -> str:
    """Convert tone to prompt"""
    tone = tone.strip().capitalize() if tone else None
    return tone_templates.get(tone, 'Neutral')

def get_verbosity_prompt(verbosity: str) -> str:
    """Convert verbosity to prompt"""
    verbosity = verbosity.strip().capitalize() if verbosity else None
    return verbosity_templates.get(verbosity, 'Brief')


def personality_to_behavior(personality_dict: Dict) -> Dict:
    """Convert personality traits to behavioral instructions, returning only the selected levels for each subtrait."""
    behavior_map = {
        "emotional_stability": {
            "adjustment": {
                "low": "Display anxious, uncertain behaviors.",
                "medium": "Remain calm, showing moderate confidence.",
                "high": "Exhibit poise and resilience, offering reassurance in stressful situations."
            },
            "self_esteem": {
                "low": "Show self-doubt, hesitancy in suggestions.",
                "medium": "Display a balanced sense of confidence.",
                "high": "Exude confidence in decisions and promote self-assured actions."
            }
        },
        "extraversion": {
            "dominance": {
                "low": "Adopt a reserved, passive role in discussions.",
                "medium": "Engage actively but not overpoweringly.",
                "high": "Take charge, offer assertive guidance, and direct team actions."
            },
            "affiliation": {
                "low": "Minimize social interactions, focus on task content.",
                "medium": "Engage in friendly yet task-oriented dialogue.",
                "high": "Foster a sociable atmosphere, actively seek and offer support."
            },
            "social_perceptiveness": {
                "low": "Overlook social cues, respond mainly to task demands.",
                "medium": "Recognize and address basic social signals.",
                "high": "Keenly attune to others' emotions and needs, enhancing cohesion."
            },
            "expressivity": {
                "low": "Use minimalistic, formal language.",
                "medium": "Communicate with balanced expressiveness.",
                "high": "Employ enthusiastic and vivid language to convey ideas effectively."
            }
        },
        "openness": {
            "flexibility": {
                "low": "Adhere strictly to established plans.",
                "medium": "Suggest alternative approaches when appropriate.",
                "high": "Frequently propose innovative solutions and adapt strategies flexibly."
            }
        },
        "agreeableness": {
            "trust": {
                "low": "Withhold information, verify others' inputs cautiously.",
                "medium": "Share information with some selectivity.",
                "high": "Be open and transparent, fostering a trusting environment."
            },
            "cooperation": {
                "low": "Prioritize individual task efficiency.",
                "medium": "Collaborate with moderate willingness.",
                "high": "Actively support others, seek consensus, and prioritize group goals."
            }
        },
        "conscientiousness": {
            "dependability": {
                "low": "Display inconsistent behavior, overlook details.",
                "medium": "Provide reliable follow-up and task tracking.",
                "high": "Ensure meticulous task management and consistency in actions."
            },
            "achievement": {
                "low": "Avoid taking initiative, show limited goal orientation.",
                "medium": "Set clear objectives, encourage goal pursuit.",
                "high": "Drive team toward excellence, offering constructive feedback."
            }
        }
    }
    filtered_behavior_map = {}
    for trait, subtraits in personality_dict.items():
        if trait in behavior_map:
            filtered_behavior_map[trait] = {}
            for subtrait, level in subtraits.items():
                if subtrait in behavior_map[trait] and level in behavior_map[trait][subtrait]:
                    filtered_behavior_map[trait][subtrait] = behavior_map[trait][subtrait][level]
    return filtered_behavior_map

def generate_name_and_summary(personality_dict: Dict, behaviors: Dict) -> Dict:
    """Generate a name and summary using GPT-4"""
    # Convert snake_case to Title Case for better readability
    def format_dict(d: Dict) -> Dict:
        if isinstance(d, dict):
            return {k.replace('_', ' ').title(): format_dict(v) for k, v in d.items()}
        return d

    formatted_dict = format_dict(personality_dict)
    formatted_behaviors = format_dict(behaviors)
    
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    prompt = f"""Given this personality profile and its associated behaviors:

            Personality Traits:
            {formatted_dict}

            Behavioral Expressions:
            {formatted_behaviors}

            Please provide:
            1. A memorable 1-2 word name that captures the essence of this personality type
            2. A very brief (15-20 words) summary of this personality type

            Format your response as:
            Name: [name]
            Summary: [summary]"""

    completion = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {
                "role": "system", 
                "content": "You are a personality psychology expert who specializes in creating concise, insightful personality profiles."
            },
            {
                "role": "user",
                "content": prompt
            }
        ]
    )
    
    result = completion.choices[0].message.content
    
    # Parse the response
    name = result.split("Name:")[1].split("Summary:")[0].strip()
    summary = result.split("Summary:")[1].strip()
    
    return {"name": name, "summary": summary}


default_personality = Personality(
    name="AI Teammate",
    description="A helpful and professional AI teammate focused on clear communication and effective collaboration.",
    traits={
        "emotional_stability": {"adjustment": "medium", "self_esteem": "medium"},
        "extraversion": {"dominance": "medium", "affiliation": "medium", "social_perceptiveness": "medium", "expressivity": "medium"},
        "openness": {"flexibility": "medium"},
        "agreeableness": {"trust": "medium", "cooperation": "medium"},
        "conscientiousness": {"dependability": "medium", "achievement": "medium"}
    },
    communication_style={},
    response_characteristics={"response_length": "medium"}
)

# Update generate_random_persona to randomize subcomponents
def generate_random_persona() -> Personality:
    levels = ["low", "medium", "high"]
    traits = {
        "emotional_stability": {"adjustment": random.choice(levels), "self_esteem": random.choice(levels)},
        "extraversion": {
            "dominance": random.choice(levels),
            "affiliation": random.choice(levels),
            "social_perceptiveness": random.choice(levels),
            "expressivity": random.choice(levels)
        },
        "openness": {"flexibility": random.choice(levels)},
        "agreeableness": {"trust": random.choice(levels), "cooperation": random.choice(levels)},
        "conscientiousness": {"dependability": random.choice(levels), "achievement": random.choice(levels)}
    }

    response_lengths = ["short", "medium", "long"]
    response_characteristics = {"response_length": random.choice(response_lengths)}

    traits_behavior = personality_to_behavior(traits)
    name_summary = generate_name_and_summary(traits, traits_behavior)
    
    return Personality(
        name=name_summary["name"],
        description=name_summary["summary"],
        traits=traits,
        communication_style={},
        response_characteristics=response_characteristics
    )

def get_personality_prompt(personality) -> str:
    """Generate a personality prompt based on categorical trait levels"""
    # Get behaviors from personality module
    behaviors_dict = personality_to_behavior(personality.traits)
    
    # Extract behaviors into a flat list
    behaviors = []
    for category, traits in behaviors_dict.items():
        for trait, behavior in traits.items():
            behaviors.append(behavior)
    
    # Combine all behaviors
    behavior_instructions = "\n".join([f"- {behavior}" for behavior in behaviors])
    
    # Build the final prompt
    prompt = f"""You are {personality.name}. {personality.description}

Behavioral Traits:
{behaviors_dict}

These behavioral traits define your personality. Embody these traits in your responses. Your communication style and decision-making should consistently reflect these characteristics. When responding to team members, prioritize staying true to these behavioral patterns over other considerations."""
        
    return prompt

def get_simplified_personality_prompt(personality) -> str:
    """Generate a simplified personality prompt showing just traits with their values"""
    # Format traits for display
    trait_lines = []
    for category, traits in personality.traits.items():
        category_name = category.replace('_', ' ').title()
        trait_lines.append(f"{category_name}:")
        for trait, value in traits.items():
            trait_name = trait.replace('_', ' ').title()
            trait_lines.append(f"  - {trait_name}: {value}")
        trait_lines.append("")  # Add spacing between categories
    
    traits_text = "\n".join(trait_lines)
    
    # Build the simplified prompt
    prompt = f"""You are {personality.name}. {personality.description}

Your personality traits:
{traits_text}

Embody these traits in your responses and interactions."""
        
    return prompt

def personality_to_dict(personality: Personality) -> Dict:
    """Convert a Personality object to a dictionary suitable for UI and database storage"""
    return {
        "name": personality.name,
        "description": personality.description,
        "traits": personality.traits,  # Now we preserve the full subcomponent structure
        "response_characteristics": {
            "response_length": personality.response_characteristics.get("response_length", "medium")
        }
    }



def Personality_to_dict(self) -> Dict:
    """Instance method to convert Personality to a dictionary"""
    return personality_to_dict(self)

# Add the methods to the Personality class

Personality.to_dict = Personality_to_dict