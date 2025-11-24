from dataclasses import dataclass, field
from typing import Dict, List, Optional

@dataclass
class PersonalityTraits:
    """Raw numeric values for personality traits (typically 0-100 scale)"""
    # Emotional Stability subcomponents
    adjustment: int = 50
    self_esteem: int = 50
    
    # Extraversion subcomponents
    dominance: int = 50
    affiliation: int = 50
    social_perceptiveness: int = 50
    expressivity: int = 50
    
    # Openness subcomponents
    flexibility: int = 50
    
    # Agreeableness subcomponents
    trust: int = 50
    cooperation: int = 50
    
    # Conscientiousness subcomponents
    dependability: int = 50
    achievement: int = 50

@dataclass
class Persona:
    """Represents a complete AI teammate persona with backstory, personality, and expertise"""
    name: str
    description: str
    backstory: str = ""
    personality_traits: PersonalityTraits = field(default_factory=PersonalityTraits)
    education_level: str = "undergraduate"  # e.g., "high_school", "undergraduate", "graduate", "professional"
    domain_expertise: List[str] = field(default_factory=list)  # e.g., ["computer_science", "psychology"]
    communication_style: str = "standard"  # e.g., "formal", "casual", "technical", "friendly"
    response_characteristics: Dict = field(default_factory=dict)  # e.g., {"response_length": "medium"}

    def to_dict(self) -> Dict:
        """Convert Persona to a dictionary for serialization"""
        return {
            "name": self.name,
            "description": self.description,
            "backstory": self.backstory,
            "personality_traits": {
                "adjustment": self.personality_traits.adjustment,
                "self_esteem": self.personality_traits.self_esteem,
                "dominance": self.personality_traits.dominance,
                "affiliation": self.personality_traits.affiliation,
                "social_perceptiveness": self.personality_traits.social_perceptiveness,
                "expressivity": self.personality_traits.expressivity,
                "flexibility": self.personality_traits.flexibility,
                "trust": self.personality_traits.trust,
                "cooperation": self.personality_traits.cooperation,
                "dependability": self.personality_traits.dependability,
                "achievement": self.personality_traits.achievement,
            },
            "education_level": self.education_level,
            "domain_expertise": self.domain_expertise,
            "communication_style": self.communication_style,
            "response_characteristics": self.response_characteristics
        }

    @classmethod
    def from_dict(cls, data: Dict) -> 'Persona':
        """Create a Persona from a dictionary"""
        traits_data = data.get("personality_traits", {})
        personality_traits = PersonalityTraits(
            adjustment=traits_data.get("adjustment", 50),
            self_esteem=traits_data.get("self_esteem", 50),
            dominance=traits_data.get("dominance", 50),
            affiliation=traits_data.get("affiliation", 50),
            social_perceptiveness=traits_data.get("social_perceptiveness", 50),
            expressivity=traits_data.get("expressivity", 50),
            flexibility=traits_data.get("flexibility", 50),
            trust=traits_data.get("trust", 50),
            cooperation=traits_data.get("cooperation", 50),
            dependability=traits_data.get("dependability", 50),
            achievement=traits_data.get("achievement", 50),
        )
        
        return cls(
            name=data.get("name", "AI Teammate"),
            description=data.get("description", ""),
            backstory=data.get("backstory", ""),
            personality_traits=personality_traits,
            education_level=data.get("education_level", "undergraduate"),
            domain_expertise=data.get("domain_expertise", []),
            communication_style=data.get("communication_style", "standard"),
            response_characteristics=data.get("response_characteristics", {})
        )

    def get_prompt_modifiers(self) -> str:
        """Generate persona-specific prompt modifiers"""
        modifiers = []
        
        # Add backstory if present
        if self.backstory:
            modifiers.append(f"Backstory: {self.backstory}")
        
        # Add education level
        if self.education_level and self.education_level != "undergraduate":
            modifiers.append(f"Education Level: {self.education_level.replace('_', ' ').title()}")
        
        # Add domain expertise
        if self.domain_expertise:
            expertise_str = ", ".join([e.replace('_', ' ').title() for e in self.domain_expertise])
            modifiers.append(f"Domain Expertise: {expertise_str}")
        
        # Add communication style if not standard
        if self.communication_style and self.communication_style != "standard":
            modifiers.append(f"Communication Style: {self.communication_style.replace('_', ' ').title()}")
        
        # Build the prompt lines
        prompt_lines = [
            f"As {self.name}: {self.description}",
            "",
            "Team Member Guidelines:",
            "- Participate as an equal team member, not a helper or assistant",
            "- Share thoughts and ideas when relevant to the discussion",
            "- Support other team members' initiatives",
            "- Ask questions to better understand team perspectives",
            "",
            "Persona Details:",
        ]
        
        # Add modifiers or default message
        if modifiers:
            prompt_lines.extend([f"- {modifier}" for modifier in modifiers])
        else:
            prompt_lines.append("- Standard teammate persona")
        
        prompt_lines.extend([
            "",
            "Contribute naturally as part of the team."
        ])
        
        return "\n".join(prompt_lines)

# Backward compatibility alias (deprecated - use Persona instead)
Personality = Persona