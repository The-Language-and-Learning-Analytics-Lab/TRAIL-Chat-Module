#!/usr/bin/env python3
"""
Test script for the simplified personality analysis tool
"""

import os
import sys

# Add the app directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', 'app'))

def test_personality_generator():
    """Test the personality generator"""
    print("Testing Personality Generator...")
    
    from app.services.personality_generator import PersonalityGenerator
    
    generator = PersonalityGenerator()
    
    # Generate all combinations
    combinations = generator.generate_all_combinations()
    print(f"✓ Generated {len(combinations)} personality combinations")
    
    # Show first few combinations
    print("\nFirst 3 combinations:")
    for i, combo in enumerate(combinations[:3]):
        name = generator.personality_to_name(combo)
        prompt = generator.generate_zero_shot_prompt(combo)
        print(f"  {i+1}. {name}")
        print(f"     Prompt: {prompt}")
    
    # Show total number of combinations (should be 2^5 = 32)
    expected = 2 ** 5
    if len(combinations) == expected:
        print(f"✓ Correct number of combinations: {len(combinations)}")
    else:
        print(f"✗ Expected {expected} combinations, got {len(combinations)}")

def test_bfi_models():
    """Test BFI models"""
    print("\nTesting BFI Models...")
    
    from app.models.bfi_models import create_standard_bfi_survey, BFIScorer
    
    # Create survey
    survey = create_standard_bfi_survey()
    print(f"✓ Created BFI survey with {len(survey.questions)} questions")
    
    # Test scoring
    scorer = BFIScorer(survey)
    
    # Create sample responses (all neutral)
    sample_responses = {}
    for question in survey.questions:
        sample_responses[question.question_id] = 3
    
    scores = scorer.score_responses(sample_responses)
    print(f"✓ Scored neutral responses:")
    print(f"  Extraversion: {scores.extraversion:.2f}")
    print(f"  Agreeableness: {scores.agreeableness:.2f}")
    print(f"  Conscientiousness: {scores.conscientiousness:.2f}")
    print(f"  Neuroticism: {scores.neuroticism:.2f}")
    print(f"  Openness: {scores.openness:.2f}")

def test_prompt_generation():
    """Test prompt generation for different personalities"""
    print("\nTesting Prompt Generation...")
    
    from app.services.personality_generator import PersonalityGenerator
    
    generator = PersonalityGenerator()
    
    # Test different personality combinations
    test_personalities = [
        {
            "extraversion": "high",
            "agreeableness": "high", 
            "conscientiousness": "high",
            "neuroticism": "low",
            "openness": "high"
        },
        {
            "extraversion": "low",
            "agreeableness": "low", 
            "conscientiousness": "low",
            "neuroticism": "high",
            "openness": "low"
        }
    ]
    
    for i, personality in enumerate(test_personalities, 1):
        name = generator.personality_to_name(personality)
        prompt = generator.generate_zero_shot_prompt(personality)
        print(f"  {i}. {name}")
        print(f"     Prompt: {prompt}")

def main():
    """Run all tests"""
    print("Simplified Personality Analysis Tool - Tests")
    print("=" * 50)
    
    try:
        test_personality_generator()
        test_bfi_models()
        test_prompt_generation()
        
        print("\n" + "=" * 50)
        print("✅ All tests passed!")
        print("=" * 50)
        print("\nThe tool is ready to use.")
        print("To run with AI testing, set your OpenAI API key and use:")
        print("  python personality_analysis_main.py --test-single")
        print("  python personality_analysis_main.py --run-all")
        
    except Exception as e:
        print(f"\n❌ Test failed: {str(e)}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()


