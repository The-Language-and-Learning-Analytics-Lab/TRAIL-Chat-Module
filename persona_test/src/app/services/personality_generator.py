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
    
    def generate_definition_prompt(self, personality: Dict[str, str]) -> str:
        """Generate a prompt with personality trait definitions for a given personality combination"""
        
        # Build simple personality list
        personality_list = []
        for trait, level in personality.items():
            personality_list.append(f"{level} {trait}")
        
        # Create personality assignment string
        personality_str = ", ".join(personality_list)
        
        # Define the Big Five personality traits
        trait_definitions = {
            "neuroticism": "The tendency to experience negative emotions such as fear, sadness, embarrassment, anger, guilt, and disgust. High scorers are more emotionally reactive and vulnerable to stress, while low scorers tend to be calm and emotionally resilient.",
            "extraversion": "A measure of sociability, energy, assertiveness, and positive emotions. High scorers are outgoing and enthusiastic, while low scorers (introverts) are more reserved and quiet.",
            "openness": "Describes intellectual curiosity, imagination, creativity, and openness to new experiences. High scorers are flexible and curious, while low scorers are conventional and prefer routine.",
            "agreeableness": "Reflects interpersonal orientation—how compassionate, cooperative, and trusting an individual is. High scorers value harmony and helping others, while low scorers may be more competitive or skeptical.",
            "conscientiousness": "Represents self-discipline, organization, responsibility, and reliability. High scorers are dependable and goal-oriented, while low scorers may be more spontaneous and less structured."
        }
        
        # Build definitions section
        definitions_list = []
        for trait, definition in trait_definitions.items():
            trait_name = trait.title()
            definitions_list.append(f"{trait_name}: {definition}")
        
        definitions_text = "\n\n".join(definitions_list)
        
        # Create the full prompt
        prompt = f"""You are working in a collaborative team setting with other peers. You have the following personality: {personality_str}.

Here are the definitions for these traits:

{definitions_text}

Please embody these personality characteristics in your responses and behavior."""
        
        return prompt
    
    def generate_definition_facets_prompt(self, personality: Dict[str, str]) -> str:
        """Generate a prompt with personality trait definitions and facets for a given personality combination"""
        
        # Build simple personality list
        personality_list = []
        for trait, level in personality.items():
            personality_list.append(f"{level} {trait}")
        
        # Create personality assignment string
        personality_str = ", ".join(personality_list)
        
        # Define the Big Five personality traits with definitions and facets
        trait_definitions_facets = {
            "neuroticism": {
                "definition": "The tendency to experience negative emotions such as fear, sadness, embarrassment, anger, guilt, and disgust. High scorers are more emotionally reactive and vulnerable to stress, while low scorers tend to be calm and emotionally resilient.",
                "facets": [
                    "Anxiety – tendency to worry and feel tense.",
                    "Angry Hostility – proneness to anger and frustration.",
                    "Depression – tendency to feel sadness, hopelessness, and guilt.",
                    "Self-Consciousness – discomfort in social situations, fear of embarrassment.",
                    "Impulsiveness – difficulty controlling cravings and urges.",
                    "Vulnerability – susceptibility to stress and being easily overwhelmed."
                ]
            },
            "extraversion": {
                "definition": "A measure of sociability, energy, assertiveness, and positive emotions. High scorers are outgoing and enthusiastic, while low scorers (introverts) are more reserved and quiet.",
                "facets": [
                    "Warmth – friendliness, affection, and personal connection with others.",
                    "Gregariousness – preference for being around others rather than alone.",
                    "Assertiveness – tendency to take charge, lead, and express opinions strongly.",
                    "Activity – energetic, fast-paced, and busy lifestyle.",
                    "Excitement-Seeking – craving stimulation and thrills.",
                    "Positive Emotions – frequent experiences of joy, happiness, and optimism."
                ]
            },
            "openness": {
                "definition": "Describes intellectual curiosity, imagination, creativity, and openness to new experiences. High scorers are flexible and curious, while low scorers are conventional and prefer routine.",
                "facets": [
                    "Fantasy – active imagination and creative thinking.",
                    "Aesthetics – appreciation for art, beauty, and aesthetics.",
                    "Feelings – awareness and openness to one's own emotions.",
                    "Actions – willingness to try new activities and experiences.",
                    "Ideas – intellectual curiosity and enjoyment of abstract thinking.",
                    "Values – openness to re-examining traditional values and beliefs."
                ]
            },
            "agreeableness": {
                "definition": "Reflects interpersonal orientation—how compassionate, cooperative, and trusting an individual is. High scorers value harmony and helping others, while low scorers may be more competitive or skeptical.",
                "facets": [
                    "Trust – belief in the honesty and good intentions of others.",
                    "Straightforwardness – honesty and sincerity in relationships.",
                    "Altruism – willingness to help others selflessly.",
                    "Compliance – tendency to avoid conflict and go along with others.",
                    "Modesty – humility versus arrogance.",
                    "Tender-Mindedness – empathy and concern for others' well-being."
                ]
            },
            "conscientiousness": {
                "definition": "Represents self-discipline, organization, responsibility, and reliability. High scorers are dependable and goal-oriented, while low scorers may be more spontaneous and less structured.",
                "facets": [
                    "Competence – belief in one's effectiveness and abilities.",
                    "Order – preference for organization and tidiness.",
                    "Dutifulness – sense of obligation and adherence to rules and ethics.",
                    "Achievement Striving – strong desire to achieve excellence.",
                    "Self-Discipline – ability to persist and stay focused on tasks.",
                    "Deliberation – tendency to think carefully before acting."
                ]
            }
        }
        
        # Build definitions and facets section
        definitions_facets_list = []
        for trait, content in trait_definitions_facets.items():
            trait_name = trait.title()
            definition = content["definition"]
            facets = content["facets"]
            
            # Format facets as bullet points
            facets_text = "\n".join([f"• {facet}" for facet in facets])
            
            definitions_facets_list.append(f"{trait_name}:\n{definition}\n\nFacets:\n{facets_text}")
        
        definitions_facets_text = "\n\n".join(definitions_facets_list)
        
        # Create the full prompt
        prompt = f"""You are working in a collaborative team setting with other peers. You have the following personality: {personality_str}.

Here are the definitions and facets for these traits:

{definitions_facets_text}

Please embody these personality characteristics in your responses and behavior."""
        
        return prompt
    
    def generate_baseline_personality(self) -> Dict[str, str]:
        """Generate a baseline personality with all traits set to medium"""
        return {trait: "medium" for trait in self.traits}
    
    def personality_to_name(self, personality: Dict[str, str]) -> str:
        """Convert personality combination to a readable name"""
        parts = []
        for trait, level in personality.items():
            if level == "high":
                parts.append(f"High_{trait}")
            elif level == "low":
                parts.append(f"Low_{trait}")
            else:  # medium
                parts.append(f"Medium_{trait}")
        return "_".join(parts)
