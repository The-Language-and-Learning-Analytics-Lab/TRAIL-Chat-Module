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
        
        # Build simple personality list
        personality_list = []
        for trait, level in personality.items():
            personality_list.append(f"{level} {trait}")
        
        # Create prompt with collaboration scenario
        personality_str = ", ".join(personality_list)
        prompt = f"You are working in a collaborative team setting with other peers. You have the following personality: {personality_str}."
        
        return prompt
    
    def personality_to_name(self, personality: Dict[str, str]) -> str:
        """Convert personality combination to a readable name"""
        parts = []
        for trait, level in personality.items():
            if level == "high":
                parts.append(f"High_{trait}")
            else:
                parts.append(f"Low_{trait}")
        return "_".join(parts)
