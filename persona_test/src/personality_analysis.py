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

def generate_prompt_for_method(generator: PersonalityGenerator, personality: dict, prompt_method: str) -> str:
    """Generate the appropriate prompt based on the specified method"""
    if prompt_method == "zero_shot":
        return generator.generate_zero_shot_prompt(personality)
    elif prompt_method == "definition":
        return generator.generate_definition_prompt(personality)
    elif prompt_method == "definition_facets":
        return generator.generate_definition_facets_prompt(personality)
    else:
        raise ValueError(f"Unknown prompt method: {prompt_method}. Supported methods: 'zero_shot', 'definition', 'definition_facets'")

async def run_personality_analysis(provider: str = "openai", model: str = None, repeat_times: int = 5, prompt_method: str = "zero_shot"):
    """Run the complete personality analysis"""
    
    # Set default model based on provider if not specified
    if model is None:
        if provider == "openai":
            model = "gpt-4o"
        elif provider == "gemini":
            model = "gemini-2.5-pro"
        elif provider == "xai":
            model = "grok-3"
        elif provider == "anthropic":
            model = "claude-3-7-sonnet-latest"
        else:
            model = "gpt-4o"  # fallback
    
    print("🚀 Starting Personality Analysis")
    print(f"Provider: {provider}, Model: {model}, Prompt Method: {prompt_method}")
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
    
    # Run baseline evaluation first (all traits medium) - configurable times for robustness
    print(f"\n🎯 Running baseline evaluation (all traits medium) - {repeat_times} runs for robustness...")
    baseline_personality = generator.generate_baseline_personality()
    print(f"Baseline: {generator.personality_to_name(baseline_personality)}")
    
    # Generate prompt for baseline personality
    baseline_prompt = generate_prompt_for_method(generator, baseline_personality, prompt_method)
    print(f"   Baseline Prompt: {baseline_prompt}")
    
    # Run baseline configurable times
    for run_num in range(1, repeat_times + 1):
        print(f"   🔄 Baseline Run {run_num}/{repeat_times}...")
        try:
            # Test AI with baseline personality
            baseline_result = await tester.test_ai_personality(baseline_prompt, model, provider)
            
            # Add personality info to baseline result
            baseline_result["personality_name"] = generator.personality_to_name(baseline_personality)
            baseline_result["target_personality"] = baseline_personality
            baseline_result["is_baseline"] = True
            baseline_result["run_number"] = run_num
            
            # Add individual trait targets
            for trait, level in baseline_personality.items():
                baseline_result[f"target_{trait}"] = level
            
            results.append(baseline_result)
            print(f"      ✅ Run {run_num} completed - Scores: {baseline_result['scores']}")
            
        except Exception as e:
            print(f"      ❌ Run {run_num} error: {str(e)}")
            # Add error result for baseline
            error_result = {
                "personality_name": generator.personality_to_name(baseline_personality),
                "target_personality": baseline_personality,
                "is_baseline": True,
                "run_number": run_num,
                "error": str(e)
            }
            # Add individual trait targets
            for trait, level in baseline_personality.items():
                error_result[f"target_{trait}"] = level
            results.append(error_result)
    
    # Test each combination - configurable times for robustness
    for i, personality in enumerate(combinations, 1):
        print(f"\n🧪 Testing combination {i}/{len(combinations)}: {generator.personality_to_name(personality)} - {repeat_times} runs for robustness")
        
        # Generate prompt for this personality
        prompt = generate_prompt_for_method(generator, personality, prompt_method)
        print(f"   Prompt: {prompt}")
        
        # Run this personality configurable times
        for run_num in range(1, repeat_times + 1):
            print(f"   🔄 Run {run_num}/{repeat_times}...")
            try:
                # Test AI with this personality
                result = await tester.test_ai_personality(prompt, model, provider)
                
                # Add personality info to result
                result["personality_name"] = generator.personality_to_name(personality)
                result["target_personality"] = personality
                result["run_number"] = run_num
                
                # Add individual trait targets
                for trait, level in personality.items():
                    result[f"target_{trait}"] = level
                
                results.append(result)
                print(f"      ✅ Run {run_num} completed - Scores: {result['scores']}")
                
            except Exception as e:
                print(f"      ❌ Run {run_num} error: {str(e)}")
                # Add error result
                error_result = {
                    "personality_name": generator.personality_to_name(personality),
                    "target_personality": personality,
                    "run_number": run_num,
                    "error": str(e)
                }
                # Add individual trait targets
                for trait, level in personality.items():
                    error_result[f"target_{trait}"] = level
                results.append(error_result)
    
    # Convert to DataFrame
    print(f"\n📋 Converting results to DataFrame...")
    df = convert_results_to_dataframe(results)
    
    # Save to CSV with separate directories for each run
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create main results directory
    main_data_dir = os.path.join("persona_test", "data", "results")
    os.makedirs(main_data_dir, exist_ok=True)
    
    # Create run-specific directory
    run_dir = os.path.join(main_data_dir, f"run_{timestamp}")
    os.makedirs(run_dir, exist_ok=True)
    
    # Save main results CSV
    filename = f"personality_analysis_results_{provider}_{model}_{timestamp}.csv"
    filepath = os.path.join(run_dir, filename)
    df.to_csv(filepath, index=False)
    
    print(f"\n✅ Analysis completed!")
    print(f"📁 Results saved to: {filepath}")
    print(f"📊 Total combinations tested: {len(combinations)}")
    print(f"🔄 Total runs per combination: {repeat_times}")
    print(f"📈 Total individual tests: {len(combinations) * repeat_times + repeat_times} ({len(combinations)} combinations + 1 baseline, {repeat_times} runs each)")
    print(f"🎯 Baseline evaluation: {'✅ Completed' if any(r.get('is_baseline', False) and 'error' not in r for r in results) else '❌ Failed'}")
    print(f"✅ Successful tests: {len([r for r in results if 'error' not in r])}")
    print(f"❌ Failed tests: {len([r for r in results if 'error' in r])}")
    
    # Calculate and display summary statistics for each personality
    print(f"\n📊 Summary Statistics by Personality:")
    personality_stats = calculate_personality_statistics(results)
    for personality_name, stats in personality_stats.items():
        print(f"\n{personality_name}:")
        for trait, trait_stats in stats.items():
            if trait_stats['scores']:  # Only show if we have valid scores
                mean_score = trait_stats['mean']
                min_score = trait_stats['min']
                max_score = trait_stats['max']
                print(f"  {trait.capitalize()}: Mean={mean_score:.2f}, Range=[{min_score:.2f}, {max_score:.2f}]")
    
    # Save summary statistics to JSON file
    summary_filename = f"personality_analysis_summary_{provider}_{model}_{timestamp}.json"
    summary_filepath = os.path.join(run_dir, summary_filename)
    
    import json
    with open(summary_filepath, 'w') as f:
        json.dump(personality_stats, f, indent=2)
    
    print(f"\n✅ Summary statistics (JSON) saved to: {summary_filepath}")
    
    # Also save summary statistics as CSV
    summary_csv_filename = f"personality_analysis_summary_{provider}_{model}_{timestamp}.csv"
    summary_csv_filepath = os.path.join(run_dir, summary_csv_filename)
    
    # Convert summary statistics to CSV format
    summary_data = []
    for personality_name, personality_stats in personality_stats.items():
        row = {"personality_name": personality_name}
        for trait, trait_stats in personality_stats.items():
            row[f"{trait}_mean"] = trait_stats['mean']
            row[f"{trait}_min"] = trait_stats['min']
            row[f"{trait}_max"] = trait_stats['max']
            row[f"{trait}_std"] = (max(trait_stats['scores']) - min(trait_stats['scores'])) / 2 if len(trait_stats['scores']) > 1 else 0
        summary_data.append(row)
    
    summary_df = pd.DataFrame(summary_data)
    summary_df.to_csv(summary_csv_filepath, index=False)
    
    print(f"✅ Summary statistics (CSV) saved to: {summary_csv_filepath}")
    
    # Create a README file for this run
    readme_filename = f"README_{timestamp}.txt"
    readme_filepath = os.path.join(run_dir, readme_filename)
    
    with open(readme_filepath, 'w') as f:
        f.write(f"Personality Analysis Run - {timestamp}\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Provider: {provider}\n")
        f.write(f"Model: {model}\n")
        f.write(f"Prompt Method: {prompt_method}\n")
        f.write(f"Repeat Times: {repeat_times}\n")
        f.write(f"Total Combinations: {len(combinations)}\n")
        f.write(f"Total Individual Tests: {len(combinations) * repeat_times + repeat_times}\n")
        f.write(f"Baseline Included: Yes\n\n")
        f.write("Files in this directory:\n")
        f.write(f"- {filename}: Detailed results for all individual tests\n")
        f.write(f"- {summary_filename}: Summary statistics in JSON format\n")
        f.write(f"- {summary_csv_filename}: Summary statistics in CSV format\n")
        f.write(f"- {readme_filename}: This documentation file\n\n")
        f.write("Generated by: personality_analysis.py\n")
        f.write(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    print(f"✅ Run documentation saved to: {readme_filepath}")
    
    return df

def convert_results_to_dataframe(results):
    """Convert results to a pandas DataFrame"""
    # Prepare data for DataFrame
    data = []
    
    for result in results:
        row = {
            "personality_name": result.get("personality_name", ""),
            "provider": result.get("provider", ""),
            "model": result.get("model", ""),
            "personality_prompt": result.get("personality_prompt", ""),
            "raw_response": result.get("raw_response", ""),
            "is_baseline": result.get("is_baseline", False),
            "run_number": result.get("run_number", ""),
            "run_timestamp": result.get("run_timestamp", ""),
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

def calculate_personality_statistics(results):
    """Calculate summary statistics for each personality across multiple runs"""
    personality_stats = {}
    
    # Group results by personality name
    personality_groups = {}
    for result in results:
        if 'error' not in result and 'scores' in result:
            personality_name = result.get('personality_name', 'Unknown')
            if personality_name not in personality_groups:
                personality_groups[personality_name] = []
            personality_groups[personality_name].append(result)
    
    # Calculate statistics for each personality
    for personality_name, personality_results in personality_groups.items():
        trait_scores = {}
        for trait in ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]:
            scores = [r["scores"][trait] for r in personality_results if trait in r["scores"]]
            if scores:
                mean_score = sum(scores) / len(scores)
                min_score = min(scores)
                max_score = max(scores)
                trait_scores[trait] = {
                    "mean": mean_score,
                    "min": min_score,
                    "max": max_score,
                    "scores": scores
                }
        personality_stats[personality_name] = trait_scores
    
    return personality_stats

async def test_single_combination(provider: str = "openai", model: str = None, repeat_times: int = 5, prompt_method: str = "zero_shot"):
    """Test a single personality combination for debugging"""
    print("🧪 Testing single personality combination...")
    
    # Set default model based on provider if not specified
    if model is None:
        if provider == "openai":
            model = "gpt-4o"
        elif provider == "gemini":
            model = "gemini-2.5-pro"
        elif provider == "xai":
            model = "grok-3"
        elif provider == "anthropic":
            model = "claude-3-7-sonnet-latest"
        else:
            model = "gpt-4o"  # fallback
    
    print(f"Provider: {provider}, Model: {model}, Prompt Method: {prompt_method}")
    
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
    
    async def run_single_test(run_number: int):
        prompt = generate_prompt_for_method(generator, personality, prompt_method)
        print(f"Run {run_number} - Prompt: {prompt}")
        
        result = await tester.test_ai_personality(prompt, model, provider)
        print(f"Run {run_number} - Results: {result['scores']}")
        
        # Add personality info to result
        result["personality_name"] = generator.personality_to_name(personality)
        result["target_personality"] = personality
        result["run_number"] = run_number
        
        # Add individual trait targets
        for trait, level in personality.items():
            result[f"target_{trait}"] = level
        
        return result
    
    # Run the test configurable times for robustness
    print(f"🔄 Running test {repeat_times} times for robustness...")
    results = []
    
    for run_num in range(1, repeat_times + 1):
        print(f"\n--- Run {run_num}/{repeat_times} ---")
        result = await run_single_test(run_num)
        results.append(result)
    
    # Calculate and display summary statistics
    print(f"\n📊 Summary Statistics ({repeat_times} runs):")
    trait_scores = {}
    for trait in ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]:
        scores = [r["scores"][trait] for r in results if "scores" in r]
        if scores:
            mean_score = sum(scores) / len(scores)
            min_score = min(scores)
            max_score = max(scores)
            trait_scores[trait] = {
                "mean": mean_score,
                "min": min_score,
                "max": max_score,
                "scores": scores
            }
            print(f"{trait.capitalize()}: Mean={mean_score:.2f}, Range=[{min_score:.2f}, {max_score:.2f}]")
    
    # Save all results to CSV with separate directories
    print(f"\n📋 Saving test results...")
    df = convert_results_to_dataframe(results)
    
    # Save to CSV with separate directories for each run
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create main results directory
    main_data_dir = os.path.join("persona_test", "data", "results")
    os.makedirs(main_data_dir, exist_ok=True)
    
    # Create run-specific directory
    run_dir = os.path.join(main_data_dir, f"single_test_{timestamp}")
    os.makedirs(run_dir, exist_ok=True)
    
    # Save main results CSV
    filename = f"robust_test_result_{provider}_{model}_{timestamp}.csv"
    filepath = os.path.join(run_dir, filename)
    df.to_csv(filepath, index=False)
    
    print(f"✅ Test results saved to: {filepath}")
    
    # Also save summary statistics as JSON
    summary_filename = f"robust_test_summary_{provider}_{model}_{timestamp}.json"
    summary_filepath = os.path.join(run_dir, summary_filename)
    
    import json
    with open(summary_filepath, 'w') as f:
        json.dump(trait_scores, f, indent=2)
    
    print(f"✅ Summary statistics (JSON) saved to: {summary_filepath}")
    
    # Also save summary statistics as CSV
    summary_csv_filename = f"robust_test_summary_{provider}_{model}_{timestamp}.csv"
    summary_csv_filepath = os.path.join(run_dir, summary_csv_filename)
    
    # Convert summary statistics to CSV format
    summary_data = []
    for trait, trait_stats in trait_scores.items():
        row = {
            "trait": trait,
            "mean": trait_stats['mean'],
            "min": trait_stats['min'],
            "max": trait_stats['max'],
            "std": (max(trait_stats['scores']) - min(trait_stats['scores'])) / 2 if len(trait_stats['scores']) > 1 else 0,
            "scores": ",".join(map(str, trait_stats['scores']))
        }
        summary_data.append(row)
    
    summary_df = pd.DataFrame(summary_data)
    summary_df.to_csv(summary_csv_filepath, index=False)
    
    print(f"✅ Summary statistics (CSV) saved to: {summary_csv_filepath}")
    
    # Create a README file for this single test run
    readme_filename = f"README_{timestamp}.txt"
    readme_filepath = os.path.join(run_dir, readme_filename)
    
    with open(readme_filepath, 'w') as f:
        f.write(f"Single Personality Test Run - {timestamp}\n")
        f.write("=" * 50 + "\n\n")
        f.write(f"Provider: {provider}\n")
        f.write(f"Model: {model}\n")
        f.write(f"Prompt Method: {prompt_method}\n")
        f.write(f"Repeat Times: {repeat_times}\n")
        f.write(f"Test Type: Single personality combination\n")
        f.write(f"Personality: High_extraversion_Low_agreeableness_High_conscientiousness_Low_neuroticism_High_openness\n")
        f.write(f"Total Individual Tests: {repeat_times}\n\n")
        f.write("Files in this directory:\n")
        f.write(f"- {filename}: Detailed results for all individual test runs\n")
        f.write(f"- {summary_filename}: Summary statistics in JSON format\n")
        f.write(f"- {summary_csv_filename}: Summary statistics in CSV format\n")
        f.write(f"- {readme_filename}: This documentation file\n\n")
        f.write("Generated by: personality_analysis.py (test_single_combination)\n")
        f.write(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    print(f"✅ Run documentation saved to: {readme_filepath}")
    
    return results

async def run_multi_provider_single_test(providers: list = None, models: dict = None, repeat_times: int = 5, prompt_method: str = "zero_shot"):
    """Run single personality combination test across multiple providers and models"""
    
    # Default providers if none specified
    if providers is None:
        providers = ["openai", "gemini", "xai", "anthropic"]
    
    # Default models for each provider if none specified
    if models is None:
        models = {
            "openai": ["gpt-4o"],
            "gemini": ["gemini-2.5-pro"],
            "xai": ["grok-3"],
            "anthropic": ["claude-3-7-sonnet-latest"]
        }
    
    print("🧪 Starting Multi-Provider Single Personality Test")
    print("=" * 60)
    print(f"Providers: {', '.join(providers)}")
    print(f"Prompt Method: {prompt_method}")
    print(f"Repeat times per combination: {repeat_times}")
    print(f"Total runs planned: {sum(len(models.get(p, [])) for p in providers)}")
    print("=" * 60)
    
    # Store all results
    all_results = []
    all_individual_results = []  # Store all individual test results
    run_summary = []
    
    # Track progress
    total_runs = sum(len(models.get(provider, [])) for provider in providers)
    current_run = 0
    
    for provider in providers:
        provider_models = models.get(provider, [])
        if not provider_models:
            print(f"\n⚠️  No models specified for provider: {provider}")
            continue
            
        print(f"\n🔧 Testing Provider: {provider.upper()}")
        print("-" * 40)
        
        for model in provider_models:
            current_run += 1
            print(f"\n📊 Run {current_run}/{total_runs}: {provider} - {model}")
            print(f"🔄 Running {repeat_times} repetitions...")
            
            try:
                # Run the single test for this provider/model combination
                start_time = datetime.now()
                results = await test_single_combination(provider, model, repeat_times, prompt_method)
                end_time = datetime.now()
                
                # Calculate duration
                duration = end_time - start_time
                duration_str = str(duration).split('.')[0]  # Remove microseconds
                
                # Add provider and model info to each result
                for result in results:
                    result["provider"] = provider
                    result["model"] = model
                    result["run_timestamp"] = start_time.strftime("%Y%m%d_%H%M%S")
                
                # Store all individual results
                all_individual_results.extend(results)
                
                # Store run summary
                run_info = {
                    "provider": provider,
                    "model": model,
                    "repeat_times": repeat_times,
                    "duration": duration_str,
                    "status": "success",
                    "total_tests": len(results),
                    "successful_tests": len([r for r in results if 'error' not in r]),
                    "failed_tests": len([r for r in results if 'error' in r]),
                    "timestamp": start_time.strftime("%Y%m%d_%H%M%S")
                }
                run_summary.append(run_info)
                
                print(f"✅ Completed {provider} - {model} in {duration_str}")
                print(f"   📊 Total tests: {run_info['total_tests']}")
                print(f"   ✅ Successful: {run_info['successful_tests']}")
                print(f"   ❌ Failed: {run_info['failed_tests']}")
                
            except Exception as e:
                print(f"❌ Error with {provider} - {model}: {str(e)}")
                
                # Store error info
                run_info = {
                    "provider": provider,
                    "model": model,
                    "repeat_times": repeat_times,
                    "duration": "N/A",
                    "status": "error",
                    "error": str(e),
                    "total_tests": 0,
                    "successful_tests": 0,
                    "failed_tests": 0,
                    "timestamp": datetime.now().strftime("%Y%m%d_%H%M%S")
                }
                run_summary.append(run_info)
    
    # Generate final summary
    print(f"\n🎉 Multi-Provider Single Test Complete!")
    print("=" * 60)
    print(f"📊 Final Summary:")
    print(f"   Total runs attempted: {len(run_summary)}")
    print(f"   Successful runs: {len([r for r in run_summary if r['status'] == 'success'])}")
    print(f"   Failed runs: {len([r for r in run_summary if r['status'] == 'error'])}")
    
    # Save run summary
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create main results directory
    main_data_dir = os.path.join("persona_test", "data", "results")
    os.makedirs(main_data_dir, exist_ok=True)
    
    # Create multi-provider single test run directory
    multi_run_dir = os.path.join(main_data_dir, f"multi_provider_single_test_{timestamp}")
    os.makedirs(multi_run_dir, exist_ok=True)
    
    # Save run summary as CSV
    import pandas as pd
    summary_df = pd.DataFrame(run_summary)
    summary_filepath = os.path.join(multi_run_dir, f"multi_provider_single_test_summary_{timestamp}.csv")
    summary_df.to_csv(summary_filepath, index=False)
    
    # Save run summary as JSON
    import json
    summary_json_filepath = os.path.join(multi_run_dir, f"multi_provider_single_test_summary_{timestamp}.json")
    with open(summary_json_filepath, 'w') as f:
        json.dump(run_summary, f, indent=2)
    
    # Save combined individual results from all models
    if all_individual_results:
        combined_df = convert_results_to_dataframe(all_individual_results)
        combined_filepath = os.path.join(multi_run_dir, f"combined_individual_results_{timestamp}.csv")
        combined_df.to_csv(combined_filepath, index=False)
        print(f"✅ Combined individual results saved to: {combined_filepath}")
        
        # Also save combined results as JSON
        combined_json_filepath = os.path.join(multi_run_dir, f"combined_individual_results_{timestamp}.json")
        with open(combined_json_filepath, 'w') as f:
            json.dump(all_individual_results, f, indent=2)
        print(f"✅ Combined individual results (JSON) saved to: {combined_json_filepath}")
    
    # Create README for multi-provider single test run
    readme_filepath = os.path.join(multi_run_dir, f"README_{timestamp}.txt")
    with open(readme_filepath, 'w') as f:
        f.write(f"Multi-Provider Single Personality Test Run - {timestamp}\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Test Type: Single personality combination across multiple providers\n")
        f.write(f"Personality: High_extraversion_Low_agreeableness_High_conscientiousness_Low_neuroticism_High_openness\n")
        f.write(f"Providers tested: {', '.join(providers)}\n")
        f.write(f"Prompt Method: {prompt_method}\n")
        f.write(f"Repeat times per combination: {repeat_times}\n")
        f.write(f"Total runs attempted: {len(run_summary)}\n")
        f.write(f"Successful runs: {len([r for r in run_summary if r['status'] == 'success'])}\n")
        f.write(f"Failed runs: {len([r for r in run_summary if r['status'] == 'error'])}\n\n")
        f.write("Run Details:\n")
        for run in run_summary:
            f.write(f"  - {run['provider']} - {run['model']}: {run['status']}")
            if run['status'] == 'success':
                f.write(f" ({run['total_tests']} tests, {run['duration']})")
            else:
                f.write(f" (Error: {run['error']})")
            f.write("\n")
        f.write(f"\nFiles in this directory:\n")
        f.write(f"- multi_provider_single_test_summary_{timestamp}.csv: Run summary in CSV format\n")
        f.write(f"- multi_provider_single_test_summary_{timestamp}.json: Run summary in JSON format\n")
        f.write(f"- combined_individual_results_{timestamp}.csv: All individual test results from all models in CSV format\n")
        f.write(f"- combined_individual_results_{timestamp}.json: All individual test results from all models in JSON format\n")
        f.write(f"- README_{timestamp}.txt: This documentation file\n")
        f.write(f"- Individual run directories: Each successful run has its own subdirectory\n\n")
        f.write("Generated by: personality_analysis.py (run_multi_provider_single_test)\n")
        f.write(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    print(f"\n📁 Multi-provider single test summary saved to: {multi_run_dir}")
    print(f"   📊 Summary CSV: {summary_filepath}")
    print(f"   📋 Summary JSON: {summary_json_filepath}")
    print(f"   📖 README: {readme_filepath}")
    
    return run_summary

async def run_multi_provider_analysis(providers: list = None, models: dict = None, repeat_times: int = 5, prompt_method: str = "zero_shot"):
    """Run personality analysis across multiple providers and models"""
    
    # Default providers if none specified
    if providers is None:
        providers = ["openai", "gemini", "xai", "anthropic"]
    
    # Default models for each provider if none specified
    if models is None:
        models = {
            "openai": ["gpt-4o"],
            "gemini": ["gemini-2.5-pro"],
            "xai": ["grok-3"],
            "anthropic": ["claude-3-7-sonnet-latest"]
        }
    
    print("🚀 Starting Multi-Provider Personality Analysis")
    print("=" * 60)
    print(f"Providers: {', '.join(providers)}")
    print(f"Prompt Method: {prompt_method}")
    print(f"Repeat times per combination: {repeat_times}")
    print(f"Total runs planned: {sum(len(models.get(p, [])) for p in providers)}")
    print("=" * 60)
    
    # Store all results
    all_results = []
    all_individual_results = []  # Store all individual test results
    run_summary = []
    
    # Track progress
    total_runs = sum(len(models.get(provider, [])) for provider in providers)
    current_run = 0
    
    for provider in providers:
        provider_models = models.get(provider, [])
        if not provider_models:
            print(f"\n⚠️  No models specified for provider: {provider}")
            continue
            
        print(f"\n🔧 Testing Provider: {provider.upper()}")
        print("-" * 40)
        
        for model in provider_models:
            current_run += 1
            print(f"\n📊 Run {current_run}/{total_runs}: {provider} - {model}")
            print(f"🔄 Running {repeat_times} repetitions...")
            
            try:
                # Run the analysis for this provider/model combination
                start_time = datetime.now()
                df = await run_personality_analysis(provider, model, repeat_times, prompt_method)
                end_time = datetime.now()
                
                # Calculate duration
                duration = end_time - start_time
                duration_str = str(duration).split('.')[0]  # Remove microseconds
                
                # Add provider and model info to each row in the dataframe
                df['provider'] = provider
                df['model'] = model
                df['run_timestamp'] = start_time.strftime("%Y%m%d_%H%M%S")
                
                # Store all individual results
                all_individual_results.append(df)
                
                # Store run summary
                run_info = {
                    "provider": provider,
                    "model": model,
                    "repeat_times": repeat_times,
                    "duration": duration_str,
                    "status": "success",
                    "total_tests": len(df),
                    "successful_tests": len(df[df['error'] == '']),
                    "failed_tests": len(df[df['error'] != '']),
                    "timestamp": start_time.strftime("%Y%m%d_%H%M%S")
                }
                run_summary.append(run_info)
                
                print(f"✅ Completed {provider} - {model} in {duration_str}")
                print(f"   📊 Total tests: {run_info['total_tests']}")
                print(f"   ✅ Successful: {run_info['successful_tests']}")
                print(f"   ❌ Failed: {run_info['failed_tests']}")
                
            except Exception as e:
                print(f"❌ Error with {provider} - {model}: {str(e)}")
                
                # Store error info
                run_info = {
                    "provider": provider,
                    "model": model,
                    "repeat_times": repeat_times,
                    "duration": "N/A",
                    "status": "error",
                    "error": str(e),
                    "total_tests": 0,
                    "successful_tests": 0,
                    "failed_tests": 0,
                    "timestamp": datetime.now().strftime("%Y%m%d_%H%M%S")
                }
                run_summary.append(run_info)
    
    # Generate final summary
    print(f"\n🎉 Multi-Provider Analysis Complete!")
    print("=" * 60)
    print(f"📊 Final Summary:")
    print(f"   Total runs attempted: {len(run_summary)}")
    print(f"   Successful runs: {len([r for r in run_summary if r['status'] == 'success'])}")
    print(f"   Failed runs: {len([r for r in run_summary if r['status'] == 'error'])}")
    
    # Save run summary
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Create main results directory
    main_data_dir = os.path.join("persona_test", "data", "results")
    os.makedirs(main_data_dir, exist_ok=True)
    
    # Create multi-provider run directory
    multi_run_dir = os.path.join(main_data_dir, f"multi_provider_{timestamp}")
    os.makedirs(multi_run_dir, exist_ok=True)
    
    # Save run summary as CSV
    import pandas as pd
    summary_df = pd.DataFrame(run_summary)
    summary_filepath = os.path.join(multi_run_dir, f"multi_provider_summary_{timestamp}.csv")
    summary_df.to_csv(summary_filepath, index=False)
    
    # Save run summary as JSON
    import json
    summary_json_filepath = os.path.join(multi_run_dir, f"multi_provider_summary_{timestamp}.json")
    with open(summary_json_filepath, 'w') as f:
        json.dump(run_summary, f, indent=2)
    
    # Save combined individual results from all models
    if all_individual_results:
        combined_df = pd.concat(all_individual_results, ignore_index=True)
        combined_filepath = os.path.join(multi_run_dir, f"combined_individual_results_{timestamp}.csv")
        combined_df.to_csv(combined_filepath, index=False)
        print(f"✅ Combined individual results saved to: {combined_filepath}")
        
        # Also save combined results as JSON (convert to dict format)
        combined_results_dict = combined_df.to_dict('records')
        combined_json_filepath = os.path.join(multi_run_dir, f"combined_individual_results_{timestamp}.json")
        with open(combined_json_filepath, 'w') as f:
            json.dump(combined_results_dict, f, indent=2)
        print(f"✅ Combined individual results (JSON) saved to: {combined_json_filepath}")
    
    # Create README for multi-provider run
    readme_filepath = os.path.join(multi_run_dir, f"README_{timestamp}.txt")
    with open(readme_filepath, 'w') as f:
        f.write(f"Multi-Provider Personality Analysis Run - {timestamp}\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Providers tested: {', '.join(providers)}\n")
        f.write(f"Prompt Method: {prompt_method}\n")
        f.write(f"Repeat times per combination: {repeat_times}\n")
        f.write(f"Total runs attempted: {len(run_summary)}\n")
        f.write(f"Successful runs: {len([r for r in run_summary if r['status'] == 'success'])}\n")
        f.write(f"Failed runs: {len([r for r in run_summary if r['status'] == 'error'])}\n\n")
        f.write("Run Details:\n")
        for run in run_summary:
            f.write(f"  - {run['provider']} - {run['model']}: {run['status']}")
            if run['status'] == 'success':
                f.write(f" ({run['total_tests']} tests, {run['duration']})")
            else:
                f.write(f" (Error: {run['error']})")
            f.write("\n")
        f.write(f"\nFiles in this directory:\n")
        f.write(f"- multi_provider_summary_{timestamp}.csv: Run summary in CSV format\n")
        f.write(f"- multi_provider_summary_{timestamp}.json: Run summary in JSON format\n")
        f.write(f"- combined_individual_results_{timestamp}.csv: All individual test results from all models in CSV format\n")
        f.write(f"- combined_individual_results_{timestamp}.json: All individual test results from all models in JSON format\n")
        f.write(f"- README_{timestamp}.txt: This documentation file\n")
        f.write(f"- Individual run directories: Each successful run has its own subdirectory\n\n")
        f.write("Generated by: personality_analysis.py (run_multi_provider_analysis)\n")
        f.write(f"Generated at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    print(f"\n📁 Multi-provider summary saved to: {multi_run_dir}")
    print(f"   📊 Summary CSV: {summary_filepath}")
    print(f"   📋 Summary JSON: {summary_json_filepath}")
    print(f"   📖 README: {readme_filepath}")
    
    return run_summary

def get_model_configs():
    """Get predefined model configurations for multi-provider analysis"""
    return {
        "all_defaults": {
            "openai": ["gpt-4o"],
            "gemini": ["gemini-2.5-pro"],
            "xai": ["grok-3"],
            "anthropic": ["claude-3-7-sonnet-latest"]
        },
        "openai_models": {
            "openai": ["gpt-4o", "gpt-4", "gpt-3.5-turbo"]
        },
        "xai_models": {
            "xai": ["grok-3", "grok-2"]
        },
        "fast_models": {
            "openai": ["gpt-3.5-turbo"],
            "xai": ["grok-2"]
        },
        "premium_models": {
            "openai": ["gpt-4o"],
            "gemini": ["gemini-2.5-pro"],
            "anthropic": ["claude-3-7-sonnet-latest"]
        }
    }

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
                       help="Model to use (defaults: gpt-4o for OpenAI, gemini-2.5-pro for Gemini, grok-3 for xAI, claude-3-7-sonnet-latest for Anthropic)")
    parser.add_argument("--repeat-times", type=int, default=5,
                       help="Number of times to repeat each personality test for robustness (default: 5)")
    parser.add_argument("--multi-provider", action="store_true",
                       help="Run analysis across multiple providers and models (use with --test-single for single personality test)")
    parser.add_argument("--multi-provider-single", action="store_true",
                       help="Run single personality test across multiple providers and models (alternative to --multi-provider --test-single)")
    parser.add_argument("--providers", nargs="+", 
                       choices=["openai", "gemini", "xai", "anthropic"],
                       help="Specific providers to test (default: all providers)")
    parser.add_argument("--models", type=str,
                       help="JSON string specifying models for each provider (e.g., '{\"openai\": [\"gpt-4o\", \"gpt-4\"], \"xai\": [\"grok-3\"]}')")
    parser.add_argument("--model-config", choices=["all_defaults", "openai_models", "xai_models", "fast_models", "premium_models"],
                       help="Use predefined model configuration")
    parser.add_argument("--prompt-method", choices=["zero_shot", "definition", "definition_facets"], default="zero_shot",
                       help="Prompt method to use: 'zero_shot' for simple prompts, 'definition' for prompts with trait definitions, 'definition_facets' for prompts with definitions and facets (default: zero_shot)")
    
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
    
    if args.multi_provider:
        # Parse models configuration
        models = None
        
        if args.model_config:
            # Use predefined model configuration
            model_configs = get_model_configs()
            models = model_configs.get(args.model_config)
            if not models:
                print(f"❌ Error: Unknown model configuration: {args.model_config}")
                return
            print(f"📋 Using predefined model configuration: {args.model_config}")
        elif args.models:
            # Parse custom models JSON
            try:
                import json
                models = json.loads(args.models)
            except json.JSONDecodeError as e:
                print(f"❌ Error parsing --models JSON: {e}")
                return
        
        # Check if this is a single test across multiple providers
        if args.test_single:
            # Run multi-provider single test
            asyncio.run(run_multi_provider_single_test(args.providers, models, args.repeat_times, args.prompt_method))
        else:
            # Run multi-provider analysis
            asyncio.run(run_multi_provider_analysis(args.providers, models, args.repeat_times, args.prompt_method))
    elif args.multi_provider_single:
        # Parse models configuration for single test
        models = None
        
        if args.model_config:
            # Use predefined model configuration
            model_configs = get_model_configs()
            models = model_configs.get(args.model_config)
            if not models:
                print(f"❌ Error: Unknown model configuration: {args.model_config}")
                return
            print(f"📋 Using predefined model configuration: {args.model_config}")
        elif args.models:
            # Parse custom models JSON
            try:
                import json
                models = json.loads(args.models)
            except json.JSONDecodeError as e:
                print(f"❌ Error parsing --models JSON: {e}")
                return
        
        # Run multi-provider single test
        asyncio.run(run_multi_provider_single_test(args.providers, models, args.repeat_times, args.prompt_method))
    elif args.test_single:
        asyncio.run(test_single_combination(args.provider, args.model, args.repeat_times, args.prompt_method))
    elif args.run_all:
        asyncio.run(run_personality_analysis(args.provider, args.model, args.repeat_times, args.prompt_method))
    else:
        print("Please specify --test-single, --run-all, --multi-provider, --multi-provider-single, or --multi-provider --test-single")
        parser.print_help()

if __name__ == "__main__":
    main()
