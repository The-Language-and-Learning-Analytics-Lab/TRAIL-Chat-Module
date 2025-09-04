#!/usr/bin/env python3
"""
Example script demonstrating how to use the Personality Analysis Tool

This script shows how to:
1. Generate personality profiles
2. Test AI agents with different personalities
3. Analyze the results
4. Generate visualizations
"""

import os
import sys
import asyncio
import json

# Add the app directory to the Python path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'app'))

from app.services.personality_analysis_tool import PersonalityAnalysisTool
from app.services.personality_generator import PersonalityGenerator, PromptGenerator
from app.services.ai_personality_tester import AIPersonalityTester
from app.models.bfi_models import BFIScores, PersonalityProfile

async def example_1_basic_usage():
    """Example 1: Basic usage with default settings"""
    print("=" * 60)
    print("Example 1: Basic Usage with Default Settings")
    print("=" * 60)
    
    # Initialize the analysis tool
    tool = PersonalityAnalysisTool()
    
    # Run a full analysis with default settings
    print("Running full analysis...")
    analysis = await tool.run_full_analysis(
        models=["gpt-4"],  # Use GPT-4 if available
        prompt_types=["short"],  # Use short prompts
        save_results=True
    )
    
    # Print summary
    print(f"\nAnalysis completed!")
    print(f"Total tests: {analysis['test_summary']['total_tests']}")
    print(f"Success rate: {analysis['test_summary']['success_rate']:.2%}")
    
    if 'alignment_analysis' in analysis:
        alignment = analysis['alignment_analysis']['average_overall_alignment']
        print(f"Average alignment: {alignment:.2%}")
    
    # Generate visualizations
    print("\nGenerating visualizations...")
    viz_files = tool.generate_visualizations(analysis)
    for viz_type, filepath in viz_files.items():
        print(f"  {viz_type}: {filepath}")
    
    return analysis

async def example_2_custom_personalities():
    """Example 2: Testing with custom personality profiles"""
    print("\n" + "=" * 60)
    print("Example 2: Custom Personality Profiles")
    print("=" * 60)
    
    # Initialize the personality generator
    generator = PersonalityGenerator()
    
    # Create custom target personalities
    target_personalities = [
        {
            "extraversion": "high",
            "agreeableness": "high",
            "conscientiousness": "medium",
            "neuroticism": "low",
            "openness": "medium"
        },
        {
            "extraversion": "low",
            "agreeableness": "medium",
            "conscientiousness": "high",
            "neuroticism": "low",
            "openness": "high"
        }
    ]
    
    # Generate personality profiles
    profiles = []
    for i, traits in enumerate(target_personalities):
        profile = generator.generate_targeted_personality(traits)
        profile.name = f"Custom_{i+1}"
        profiles.append(profile)
        print(f"Generated profile {i+1}: {profile.name}")
        print(f"  Description: {profile.description}")
        print(f"  Scores: {profile.bfi_scores.to_dict()}")
    
    # Run analysis with custom profiles
    tool = PersonalityAnalysisTool()
    analysis = await tool.run_full_analysis(
        target_personalities=target_personalities,
        models=["gpt-4"],
        prompt_types=["short", "long"],
        save_results=True
    )
    
    print(f"\nCustom analysis completed!")
    print(f"Success rate: {analysis['test_summary']['success_rate']:.2%}")
    
    return analysis

async def example_3_single_test():
    """Example 3: Running a single test"""
    print("\n" + "=" * 60)
    print("Example 3: Single Test")
    print("=" * 60)
    
    # Initialize the tester
    tester = AIPersonalityTester()
    
    # Run a single test
    print("Testing extraversion with short prompt...")
    result = await tester.test_ai_personality_openai(
        personality_type="extraversion",
        prompt_type="short",
        model="gpt-4"
    )
    
    print(f"\nTest Results:")
    print(f"  Model: {result['model']}")
    print(f"  Personality type: {result['personality_type']}")
    print(f"  Prompt type: {result['prompt_type']}")
    print(f"  Scores:")
    for trait, score in result['scores'].items():
        print(f"    {trait}: {score:.2f}")
    
    # Save the result
    filepath = tester.save_results({"results": [result]}, "single_test_example.json")
    print(f"\nResults saved to: {filepath}")
    
    return result

async def example_4_prompt_comparison():
    """Example 4: Comparing different prompt types"""
    print("\n" + "=" * 60)
    print("Example 4: Prompt Type Comparison")
    print("=" * 60)
    
    # Initialize the prompt generator
    prompt_generator = PromptGenerator()
    
    # Show available prompt types
    print("Available prompt types:")
    for ptype in prompt_generator.get_available_prompt_types():
        print(f"  - {ptype}")
    
    # Show example prompts for extraversion
    print("\nExample prompts for 'extraversion':")
    for ptype in ["zero_shot", "short", "long"]:
        prompt = prompt_generator.generate_prompt("extraversion", ptype)
        print(f"\n{ptype.upper()} prompt:")
        print(f"  {prompt[:100]}..." if len(prompt) > 100 else f"  {prompt}")
    
    # Run comparison test
    tool = PersonalityAnalysisTool()
    analysis = await tool.run_full_analysis(
        models=["gpt-4"],
        prompt_types=["zero_shot", "short", "long"],
        save_results=True
    )
    
    print(f"\nPrompt comparison completed!")
    print(f"Success rate: {analysis['test_summary']['success_rate']:.2%}")
    
    # Show prompt type analysis
    if 'prompt_type_analysis' in analysis:
        print("\nPrompt Type Analysis:")
        for ptype, data in analysis['prompt_type_analysis'].items():
            print(f"  {ptype}: {data['test_count']} tests")
            avg_scores = data['average_scores']
            print(f"    Average extraversion: {avg_scores.get('extraversion', 0):.2f}")
    
    return analysis

async def example_5_comprehensive_analysis():
    """Example 5: Comprehensive analysis with multiple models and prompt types"""
    print("\n" + "=" * 60)
    print("Example 5: Comprehensive Analysis")
    print("=" * 60)
    
    # Check available models
    available_models = ["gpt-4"]
    if os.getenv("GEMINI_API_KEY"):
        available_models.append("gemini-pro")
    if os.getenv("XAI_API_KEY"):
        available_models.append("grok-4")
    if os.getenv("ANTHROPIC_API_KEY"):
        available_models.append("claude-3-7-sonnet-latest")
    
    print(f"Available models: {available_models}")
    
    # Run comprehensive analysis
    tool = PersonalityAnalysisTool()
    analysis = await tool.run_full_analysis(
        models=available_models,
        prompt_types=["zero_shot", "short", "long"],
        save_results=True
    )
    
    print(f"\nComprehensive analysis completed!")
    print(f"Total tests: {analysis['test_summary']['total_tests']}")
    print(f"Success rate: {analysis['test_summary']['success_rate']:.2%}")
    
    # Show model comparison
    if 'model_comparison' in analysis:
        print("\nModel Comparison:")
        for model, data in analysis['model_comparison'].items():
            print(f"  {model}: {data['test_count']} tests")
            avg_scores = data['average_scores']
            print(f"    Average scores: {avg_scores}")
    
    # Show alignment analysis
    if 'alignment_analysis' in analysis:
        alignment = analysis['alignment_analysis']
        print(f"\nAlignment Analysis:")
        print(f"  Overall alignment: {alignment['average_overall_alignment']:.2%}")
        print(f"  Trait alignments: {alignment['average_trait_alignments']}")
    
    # Generate visualizations
    print("\nGenerating visualizations...")
    viz_files = tool.generate_visualizations(analysis)
    for viz_type, filepath in viz_files.items():
        print(f"  {viz_type}: {filepath}")
    
    return analysis

def main():
    """Main function to run all examples"""
    print("Personality Analysis Tool - Examples")
    print("=" * 60)
    
    # Check for API keys
    if not os.getenv("OPENAI_API_KEY") and not os.getenv("GEMINI_API_KEY") and not os.getenv("XAI_API_KEY") and not os.getenv("ANTHROPIC_API_KEY"):
        print("❌ Error: No API keys found!")
        print("Please set one or more of the following environment variables:")
        print("  - OPENAI_API_KEY (for GPT models)")
        print("  - GEMINI_API_KEY (for Gemini models)")
        print("  - XAI_API_KEY (for Grok models)")
        print("  - ANTHROPIC_API_KEY (for Claude models)")
        return
    
    async def run_examples():
        # Run examples
        await example_1_basic_usage()
        await example_2_custom_personalities()
        await example_3_single_test()
        await example_4_prompt_comparison()
        await example_5_comprehensive_analysis()
        
        print("\n" + "=" * 60)
        print("All examples completed!")
        print("=" * 60)
    
    # Run all examples
    asyncio.run(run_examples())

if __name__ == "__main__":
    main()


