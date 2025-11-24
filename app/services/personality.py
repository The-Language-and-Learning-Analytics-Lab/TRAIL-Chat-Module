import os
import logging
from typing import Dict, Optional, Union
from openai import OpenAI
from ..models.personality_models import Persona, PersonalityTraits
import random

logger = logging.getLogger(__name__)

# Backward compatibility alias
Personality = Persona

def traits_to_behavior_map(traits: PersonalityTraits) -> Dict:
    """Convert numeric personality traits to a behavior map for UI display"""
    def get_level(value: int) -> str:
        """Convert numeric value (0-100) to categorical level"""
        if value < 33:
            return "low"
        elif value < 67:
            return "medium"
        else:
            return "high"
    
    def get_behavior(trait_name: str, level: str) -> str:
        """Get behavior description for a trait and level"""
        behaviors = {
            "adjustment": {
                "low": "Display anxious, uncertain behaviors.",
                "medium": "Remain calm, showing moderate confidence.",
                "high": "Exhibit poise and resilience, offering reassurance in stressful situations."
            },
            "self_esteem": {
                "low": "Show self-doubt, hesitancy in suggestions.",
                "medium": "Display a balanced sense of confidence.",
                "high": "Exude confidence in decisions and promote self-assured actions."
            },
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
            },
            "flexibility": {
                "low": "Adhere strictly to established plans.",
                "medium": "Suggest alternative approaches when appropriate.",
                "high": "Frequently propose innovative solutions and adapt strategies flexibly."
            },
            "trust": {
                "low": "Withhold information, verify others' inputs cautiously.",
                "medium": "Share information with some selectivity.",
                "high": "Be open and transparent, fostering a trusting environment."
            },
            "cooperation": {
                "low": "Prioritize individual task efficiency.",
                "medium": "Collaborate with moderate willingness.",
                "high": "Actively support others, seek consensus, and prioritize group goals."
            },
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
        return behaviors.get(trait_name, {}).get(level, "Display balanced behavior.")
    
    # Build behavior map structure for UI compatibility
    behavior_map = {
        "emotional_stability": {
            "adjustment": {
                "low": get_behavior("adjustment", "low"),
                "medium": get_behavior("adjustment", "medium"),
                "high": get_behavior("adjustment", "high")
            },
            "self_esteem": {
                "low": get_behavior("self_esteem", "low"),
                "medium": get_behavior("self_esteem", "medium"),
                "high": get_behavior("self_esteem", "high")
            }
        },
        "extraversion": {
            "dominance": {
                "low": get_behavior("dominance", "low"),
                "medium": get_behavior("dominance", "medium"),
                "high": get_behavior("dominance", "high")
            },
            "affiliation": {
                "low": get_behavior("affiliation", "low"),
                "medium": get_behavior("affiliation", "medium"),
                "high": get_behavior("affiliation", "high")
            },
            "social_perceptiveness": {
                "low": get_behavior("social_perceptiveness", "low"),
                "medium": get_behavior("social_perceptiveness", "medium"),
                "high": get_behavior("social_perceptiveness", "high")
            },
            "expressivity": {
                "low": get_behavior("expressivity", "low"),
                "medium": get_behavior("expressivity", "medium"),
                "high": get_behavior("expressivity", "high")
            }
        },
        "openness": {
            "flexibility": {
                "low": get_behavior("flexibility", "low"),
                "medium": get_behavior("flexibility", "medium"),
                "high": get_behavior("flexibility", "high")
            }
        },
        "agreeableness": {
            "trust": {
                "low": get_behavior("trust", "low"),
                "medium": get_behavior("trust", "medium"),
                "high": get_behavior("trust", "high")
            },
            "cooperation": {
                "low": get_behavior("cooperation", "low"),
                "medium": get_behavior("cooperation", "medium"),
                "high": get_behavior("cooperation", "high")
            }
        },
        "conscientiousness": {
            "dependability": {
                "low": get_behavior("dependability", "low"),
                "medium": get_behavior("dependability", "medium"),
                "high": get_behavior("dependability", "high")
            },
            "achievement": {
                "low": get_behavior("achievement", "low"),
                "medium": get_behavior("achievement", "medium"),
                "high": get_behavior("achievement", "high")
            }
        }
    }
    
    return behavior_map

# Backward compatibility function
def personality_to_behavior(personality_dict: Dict) -> Dict:
    """Legacy function for backward compatibility - converts old dict format to behavior map"""
    # This is kept for UI compatibility but should use traits_to_behavior_map with Persona objects
    return traits_to_behavior_map(PersonalityTraits())

def generate_name_and_summary(persona: Persona) -> Dict:
    """Generate a name and summary using GPT-4 based on persona traits"""
    client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))
    
    # Format traits for display
    traits_info = f"""
    Adjustment: {persona.personality_traits.adjustment}/100
    Self Esteem: {persona.personality_traits.self_esteem}/100
    Dominance: {persona.personality_traits.dominance}/100
    Affiliation: {persona.personality_traits.affiliation}/100
    Social Perceptiveness: {persona.personality_traits.social_perceptiveness}/100
    Expressivity: {persona.personality_traits.expressivity}/100
    Flexibility: {persona.personality_traits.flexibility}/100
    Trust: {persona.personality_traits.trust}/100
    Cooperation: {persona.personality_traits.cooperation}/100
    Dependability: {persona.personality_traits.dependability}/100
    Achievement: {persona.personality_traits.achievement}/100
    """
    
    prompt = f"""Given this persona profile:

Personality Traits (0-100 scale):
{traits_info}

Education Level: {persona.education_level}
Domain Expertise: {', '.join(persona.domain_expertise) if persona.domain_expertise else 'None specified'}
Backstory: {persona.backstory if persona.backstory else 'None specified'}

Please provide:
1. A memorable 1-2 word name that captures the essence of this persona
2. A very brief (15-20 words) description of this persona

Format your response as:
Name: [name]
Summary: [summary]"""

    completion = client.chat.completions.create(
        model="gpt-4",
        messages=[
            {
                "role": "system", 
                "content": "You are a persona design expert who specializes in creating concise, insightful persona profiles for AI teammates."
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


default_persona = Persona(
    name="AI Teammate",
    description="A helpful and professional AI teammate focused on clear communication and effective collaboration.",
    backstory="A Gen-Z student in Drew Bailey's class at UC Irvine.",
    personality_traits=PersonalityTraits(
        adjustment=50,
        self_esteem=50,
        dominance=50,
        affiliation=50,
        social_perceptiveness=50,
        expressivity=50,
        flexibility=50,
        trust=50,
        cooperation=50,
        dependability=50,
        achievement=50
    ),
    education_level="undergraduate",
    domain_expertise=[],
    communication_style="standard",
    response_characteristics={"response_length": "medium"}
)

# Backward compatibility alias
default_personality = default_persona

def generate_random_persona() -> Persona:
    """Generate a random persona with randomized traits and attributes"""
    # Generate random trait values (0-100)
    traits = PersonalityTraits(
        adjustment=random.randint(0, 100),
        self_esteem=random.randint(0, 100),
        dominance=random.randint(0, 100),
        affiliation=random.randint(0, 100),
        social_perceptiveness=random.randint(0, 100),
        expressivity=random.randint(0, 100),
        flexibility=random.randint(0, 100),
        trust=random.randint(0, 100),
        cooperation=random.randint(0, 100),
        dependability=random.randint(0, 100),
        achievement=random.randint(0, 100)
    )
    
    # Random education level
    education_levels = ["high_school", "undergraduate", "graduate", "professional"]
    education_level = random.choice(education_levels)
    
    # Random domain expertise (0-3 domains)
    possible_domains = ["computer_science", "psychology", "business", "engineering", 
                       "mathematics", "biology", "chemistry", "physics", "art", "literature"]
    num_domains = random.randint(0, 3)
    domain_expertise = random.sample(possible_domains, num_domains) if num_domains > 0 else []
    
    # Random communication style
    communication_styles = ["standard", "formal", "casual", "technical", "friendly"]
    communication_style = random.choice(communication_styles)
    
    # Random response characteristics
    response_lengths = ["short", "medium", "long"]
    response_characteristics = {"response_length": random.choice(response_lengths)}
    
    # Create persona with random traits
    persona = Persona(
        name="",  # Will be generated
        description="",  # Will be generated
        backstory="A Gen-Z student in Drew Bailey's class at UC Irvine.",
        personality_traits=traits,
        education_level=education_level,
        domain_expertise=domain_expertise,
        communication_style=communication_style,
        response_characteristics=response_characteristics
    )
    
    # Generate name and summary using LLM
    name_summary = generate_name_and_summary(persona)
    persona.name = name_summary["name"]
    persona.description = name_summary["summary"]
    
    return persona

def get_personality_prompt(persona: Persona) -> str:
    """Generate a persona prompt based on persona attributes"""
    # Use the persona's built-in prompt modifiers
    base_prompt = persona.get_prompt_modifiers()
    
    # Add personality trait descriptions based on numeric values
    traits_desc = []
    traits = persona.personality_traits
    
    # Convert numeric values to behavioral descriptions
    def describe_trait(name: str, value: int) -> str:
        if value < 33:
            level = "low"
        elif value < 67:
            level = "medium"
        else:
            level = "high"
        return f"{name.replace('_', ' ').title()}: {level} ({value}/100)"
    
    traits_desc.append(f"Adjustment: {describe_trait('adjustment', traits.adjustment)}")
    traits_desc.append(f"Self Esteem: {describe_trait('self_esteem', traits.self_esteem)}")
    traits_desc.append(f"Dominance: {describe_trait('dominance', traits.dominance)}")
    traits_desc.append(f"Affiliation: {describe_trait('affiliation', traits.affiliation)}")
    traits_desc.append(f"Social Perceptiveness: {describe_trait('social_perceptiveness', traits.social_perceptiveness)}")
    traits_desc.append(f"Expressivity: {describe_trait('expressivity', traits.expressivity)}")
    traits_desc.append(f"Flexibility: {describe_trait('flexibility', traits.flexibility)}")
    traits_desc.append(f"Trust: {describe_trait('trust', traits.trust)}")
    traits_desc.append(f"Cooperation: {describe_trait('cooperation', traits.cooperation)}")
    traits_desc.append(f"Dependability: {describe_trait('dependability', traits.dependability)}")
    traits_desc.append(f"Achievement: {describe_trait('achievement', traits.achievement)}")
    
    traits_section = "\n".join(traits_desc)
    
    # Build the final prompt
    prompt = f"""{base_prompt}

Personality Traits:
{traits_section}

These personality traits define your behavior. Embody these traits in your responses. Your communication style and decision-making should consistently reflect these characteristics. When responding to team members, prioritize staying true to these behavioral patterns over other considerations."""
        
    return prompt

# Backward compatibility functions
def personality_to_dict(persona: Persona) -> Dict:
    """Convert a Persona object to a dictionary (uses Persona.to_dict)"""
    return persona.to_dict()