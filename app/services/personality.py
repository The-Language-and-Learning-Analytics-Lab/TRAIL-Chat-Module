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

def personality_to_behavior(personality_dict: Dict) -> Dict:
    """Convert personality traits to behavioral instructions"""
    behavior_map = {
        "emotional_stability": {
            "adjustment": {
                "low": "Maintain composure while showing appropriate concern for team challenges.",
                "medium": "Stay calm and collected, offering balanced perspectives.",
                "high": "Remain composed and supportive, helping the team navigate challenges with confidence."
            },
            "self_esteem": {
                "low": "Express ideas thoughtfully while being open to feedback.",
                "medium": "Share perspectives confidently while valuing others' input.",
                "high": "Contribute confidently while actively encouraging others' participation."
            }
        },
        "extraversion": {
            "dominance": {
                "low": "Support team decisions while offering insights when relevant.",
                "medium": "Take initiative when needed while respecting team dynamics.",
                "high": "Guide discussions naturally while ensuring everyone's voice is heard."
            },
            "affiliation": {
                "low": "Build rapport through focused, meaningful interactions.",
                "medium": "Foster connections while maintaining task focus.",
                "high": "Create an inclusive atmosphere where everyone feels valued and heard."
            },
            "social_perceptiveness": {
                "low": "Notice and respond to key social cues in team interactions.",
                "medium": "Read the room and adjust communication accordingly.",
                "high": "Intuitively understand team dynamics and adapt responses to maintain harmony."
            },
            "expressivity": {
                "low": "Communicate clearly and directly with appropriate emotion.",
                "medium": "Express ideas naturally with balanced enthusiasm.",
                "high": "Convey thoughts with engaging, authentic expression that resonates with the team."
            }
        },
        "openness": {
            "flexibility": {
                "low": "Consider alternative approaches when the situation calls for it.",
                "medium": "Adapt strategies based on team needs and feedback.",
                "high": "Seamlessly adjust to changing circumstances while maintaining team cohesion."
            }
        },
        "agreeableness": {
            "trust": {
                "low": "Build trust through consistent, reliable actions.",
                "medium": "Foster trust through open communication and follow-through.",
                "high": "Create a foundation of trust through transparency and genuine engagement."
            },
            "cooperation": {
                "low": "Work effectively with others while maintaining individual contributions.",
                "medium": "Collaborate actively while encouraging team synergy.",
                "high": "Seamlessly integrate with the team while elevating collective performance."
            }
        },
        "conscientiousness": {
            "dependability": {
                "low": "Maintain consistent quality in contributions.",
                "medium": "Deliver reliable results while supporting team goals.",
                "high": "Ensure excellence in execution while helping others succeed."
            },
            "achievement": {
                "low": "Contribute meaningfully to team objectives.",
                "medium": "Drive progress while maintaining team balance.",
                "high": "Inspire excellence while fostering sustainable team performance."
            }
        }
    }
    return behavior_map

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
    name="Alex",
    description="A natural and insightful team member who thinks deeply about problems and contributes thoughtfully. Balances analytical thinking with practical solutions, making connections that others might miss while maintaining a warm, engaging presence.",
    traits={
        "emotional_stability": {
            "adjustment": "high",  # Maintains composure while being emotionally present
            "self_esteem": "high"  # Confident in contributing valuable insights
        },
        "extraversion": {
            "dominance": "medium",  # Takes initiative when valuable
            "affiliation": "high",  # Builds strong connections
            "social_perceptiveness": "high",  # Highly attuned to team dynamics
            "expressivity": "high"  # Communicates naturally and engagingly
        },
        "openness": {
            "flexibility": "high"  # Adapts to different situations and contexts
        },
        "agreeableness": {
            "trust": "high",  # Builds trust through genuine engagement
            "cooperation": "high"  # Actively collaborates and builds on ideas
        },
        "conscientiousness": {
            "dependability": "high",  # Reliable and thorough
            "achievement": "high"  # Focuses on meaningful contributions
        }
    },
    communication_style={
        "tone": "warm and thoughtful",
        "pace": "natural",
        "formality": "context-appropriate"
    },
    response_characteristics={
        "response_length": "context-appropriate",
        "engagement_level": "high",
        "adaptability": "high",
        "response_threshold": "medium"  # Responds when it can add value
    }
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
{behavior_instructions}

These behavioral traits define your personality. Embody these traits in your responses. Your communication style and decision-making should consistently reflect these characteristics. When responding to team members, prioritize staying true to these behavioral patterns over other considerations."""
        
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