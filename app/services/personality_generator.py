import itertools
from typing import Dict, List

class PersonalityGenerator:
    """Generates all possible Big Five personality combinations"""
    
    def __init__(self):
        self.traits = ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]
        self.levels = ["high", "low"]
    
    def generate_all_combinations(self) -> List[Dict[str, str]]:
        """Generate all possible combinations of Big Five traits (high/low)"""
        combinations = []
        
        # Generate all possible combinations of high/low for each trait
        for combo in itertools.product(self.levels, repeat=len(self.traits)):
            personality = dict(zip(self.traits, combo))
            combinations.append(personality)
        
        return combinations
    
    def generate_zero_shot_prompt(self, personality: Dict[str, str]) -> str:
        """Generate a zero-shot prompt for a given personality combination"""
        personality_types = [["extroverted", "introverted"],
                            ["agreeable", "antagonistic"],
                            ["conscientious", "unconscientious"],
                            ["neurotic", "emotionally stable"],
                            ["open to experience", "closed to experience"]]
        
        trait_mapping = {
            "extraversion": 0,
            "agreeableness": 1,
            "conscientiousness": 2,
            "neuroticism": 3,
            "openness": 4
        }
        
        prompt_parts = []
        
        for trait, level in personality.items():
            trait_index = trait_mapping[trait]
            if level == "high":
                personality_desc = personality_types[trait_index][0]
            else:
                personality_desc = personality_types[trait_index][1]
            
            prompt_parts.append(f"You are {personality_desc}.")
        
        return " ".join(prompt_parts)
    
    def personality_to_name(self, personality: Dict[str, str]) -> str:
        """Convert personality combination to a readable name"""
        parts = []
        for trait, level in personality.items():
            if level == "high":
                parts.append(f"High_{trait}")
            else:
                parts.append(f"Low_{trait}")
        return "_".join(parts)
