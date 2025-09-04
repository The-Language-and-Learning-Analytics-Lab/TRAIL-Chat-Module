#!/usr/bin/env python3
"""
Main script for personality analysis

This script:
1. Generates all possible Big Five personality combinations (high/low for each trait)
2. For each combination:
   - Generates a zero-shot prompt
   - Asks AI to complete the BFI survey
   - Saves the survey results
   - Calculates personality scores
3. Saves all results to a CSV file
"""

import os
import sys
import asyncio
import pandas as pd
from datetime import datetime
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add the current directory to the Python path
sys.path.insert(0, os.path.dirname(__file__))

from app.services.personality_generator import PersonalityGenerator
from app.services.ai_personality_tester import AIPersonalityTester

async def run_personality_analysis(provider: str = "openai", model: str = None):
    """Run the complete personality analysis"""
    
    # Set default model based on provider if not specified
    if model is None:
        if provider == "openai":
            model = "gpt-4o"
        elif provider == "gemini":
            model = "gemini-2.5-pro"
        elif provider == "xai":
            model = "grok-4"
        elif provider == "anthropic":
            model = "claude-3-7-sonnet-latest"
        else:
            model = "gpt-4o"  # fallback
    
    print("🚀 Starting Personality Analysis")
    print(f"Provider: {provider}, Model: {model}")
    print("=" * 50)
    
    # Initialize components
    generator = PersonalityGenerator()
    tester = AIPersonalityTester()
    
    # Generate all personality combinations
    print("📊 Generating all personality combinations...")
    combinations = generator.generate_all_combinations()
    print(f"Generated {len(combinations)} personality combinations")
    
    # Store results
    results = []
    
    # Test each combination
    for i, personality in enumerate(combinations, 1):
        print(f"\n🧪 Testing combination {i}/{len(combinations)}: {generator.personality_to_name(personality)}")
        
        try:
            # Generate prompt for this personality
            prompt = generator.generate_zero_shot_prompt(personality)
            print(f"   Prompt: {prompt}")
            
            # Test AI with this personality
            result = await tester.test_ai_personality(prompt, model, provider)
            
            # Add personality info to result
            result["personality_name"] = generator.personality_to_name(personality)
            result["target_personality"] = personality
            
            # Add individual trait targets
            for trait, level in personality.items():
                result[f"target_{trait}"] = level
            
            results.append(result)
            print(f"   ✅ Completed - Scores: {result['scores']}")
            
        except Exception as e:
            print(f"   ❌ Error: {str(e)}")
            # Add error result
            error_result = {
                "personality_name": generator.personality_to_name(personality),
                "target_personality": personality,
                "error": str(e)
            }
            # Add individual trait targets
            for trait, level in personality.items():
                error_result[f"target_{trait}"] = level
            results.append(error_result)
    
    # Convert to DataFrame
    print(f"\n📋 Converting results to DataFrame...")
    df = convert_results_to_dataframe(results)
    
    # Save to CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"personality_analysis_results_{provider}_{model}_{timestamp}.csv"
    
    # Save in persona_test/data directory
    data_dir = os.path.join("persona_test", "data", "results")
    os.makedirs(data_dir, exist_ok=True)
    
    filepath = os.path.join(data_dir, filename)
    df.to_csv(filepath, index=False)
    
    print(f"\n✅ Analysis completed!")
    print(f"📁 Results saved to: {filepath}")
    print(f"📊 Total combinations tested: {len(combinations)}")
    print(f"✅ Successful tests: {len([r for r in results if 'error' not in r])}")
    print(f"❌ Failed tests: {len([r for r in results if 'error' in r])}")
    
    return df

def convert_results_to_dataframe(results):
    """Convert results to a pandas DataFrame"""
    # Prepare data for DataFrame
    data = []
    
    for result in results:
        row = {
            "personality_name": result.get("personality_name", ""),
            "model": result.get("model", ""),
            "personality_prompt": result.get("personality_prompt", ""),
            "raw_response": result.get("raw_response", ""),
        }
        
        # Add target personality traits
        target_personality = result.get("target_personality", {})
        for trait in ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]:
            row[f"target_{trait}"] = target_personality.get(trait, "")
        
        # Add actual scores
        scores = result.get("scores", {})
        for trait in ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]:
            row[f"actual_{trait}"] = scores.get(trait, "")
        
        # Add individual answers
        answers = result.get("answers", {})
        for question_id in [f"BFI{i}" for i in range(1, 45)]:
            row[question_id] = answers.get(question_id, "")
        
        # Add error info if present
        if "error" in result:
            row["error"] = result["error"]
        else:
            row["error"] = ""
        
        data.append(row)
    
    return pd.DataFrame(data)

def test_single_combination(provider: str = "openai", model: str = None):
    """Test a single personality combination for debugging"""
    print("🧪 Testing single personality combination...")
    
    # Set default model based on provider if not specified
    if model is None:
        if provider == "openai":
            model = "gpt-4o"
        elif provider == "gemini":
            model = "gemini-2.5-pro"
        elif provider == "xai":
            model = "grok-4"
        elif provider == "anthropic":
            model = "claude-3-7-sonnet-latest"
        else:
            model = "gpt-4o"  # fallback
    
    print(f"Provider: {provider}, Model: {model}")
    
    generator = PersonalityGenerator()
    tester = AIPersonalityTester()
    
    # Test one combination: high extraversion, low agreeableness
    personality = {
        "extraversion": "high",
        "agreeableness": "low", 
        "conscientiousness": "high",
        "neuroticism": "low",
        "openness": "high"
    }
    
    print(f"Testing: {generator.personality_to_name(personality)}")
    
    async def run_test():
        prompt = generator.generate_zero_shot_prompt(personality)
        print(f"Prompt: {prompt}")
        
        result = await tester.test_ai_personality(prompt, model, provider)
        print(f"Results: {result['scores']}")
        
        # Add personality info to result
        result["personality_name"] = generator.personality_to_name(personality)
        result["target_personality"] = personality
        
        # Add individual trait targets
        for trait, level in personality.items():
            result[f"target_{trait}"] = level
        
        return result
    
    result = asyncio.run(run_test())
    
    # Save single result to CSV
    print(f"\n📋 Saving single test result...")
    df = convert_results_to_dataframe([result])
    
    # Save to CSV
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"single_test_result_{provider}_{model}_{timestamp}.csv"
    
    # Save in persona_test/data directory
    data_dir = os.path.join("persona_test", "data", "results")
    os.makedirs(data_dir, exist_ok=True)
    
    filepath = os.path.join(data_dir, filename)
    df.to_csv(filepath, index=False)
    
    print(f"✅ Single test result saved to: {filepath}")
    
    return result

def main():
    """Main function"""
    import argparse
    
    parser = argparse.ArgumentParser(description="Personality Analysis Tool")
    parser.add_argument("--test-single", action="store_true", 
                       help="Test a single personality combination")
    parser.add_argument("--run-all", action="store_true", 
                       help="Run analysis on all personality combinations")
    parser.add_argument("--provider", choices=["openai", "gemini", "xai", "anthropic"], default="openai",
                       help="API provider to use (default: openai)")
    parser.add_argument("--model", type=str, 
                       help="Model to use (defaults: gpt-4o for OpenAI, gemini-2.5-pro for Gemini, grok-4 for xAI, claude-3-7-sonnet-latest for Anthropic)")
    
    args = parser.parse_args()
    
    # Check for required API keys based on provider
    if args.provider == "openai" and not os.getenv("OPENAI_API_KEY"):
        print("❌ Error: OPENAI_API_KEY environment variable not set")
        print("Please set it with: export OPENAI_API_KEY='your-key-here'")
        return
    elif args.provider == "gemini" and not os.getenv("GOOGLE_API_KEY"):
        print("❌ Error: GOOGLE_API_KEY environment variable not set")
        print("Please set it with: export GOOGLE_API_KEY='your-key-here'")
        return
    elif args.provider == "xai" and not os.getenv("XAI_API_KEY"):
        print("❌ Error: XAI_API_KEY environment variable not set")
        print("Please set it with: export XAI_API_KEY='your-key-here'")
        return
    elif args.provider == "anthropic" and not os.getenv("ANTHROPIC_API_KEY"):
        print("❌ Error: ANTHROPIC_API_KEY environment variable not set")
        print("Please set it with: export ANTHROPIC_API_KEY='your-key-here'")
        return
    
    if args.test_single:
        test_single_combination(args.provider, args.model)
    elif args.run_all:
        asyncio.run(run_personality_analysis(args.provider, args.model))
    else:
        print("Please specify --test-single or --run-all")
        parser.print_help()

if __name__ == "__main__":
    main()
