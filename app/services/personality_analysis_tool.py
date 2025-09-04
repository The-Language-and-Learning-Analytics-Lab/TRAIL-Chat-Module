import os
import json
import logging
import asyncio
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
from ..models.bfi_models import BFISurvey, BFIScorer, BFIScores, PersonalityProfile, create_standard_bfi_survey
from ..services.personality_generator import PersonalityGenerator, PromptGenerator
from ..services.ai_personality_tester import AIPersonalityTester

logger = logging.getLogger(__name__)

class PersonalityAnalysisTool:
    """Main tool for analyzing AI personality consistency using BFI testing"""
    
    def __init__(self):
        self.personality_generator = PersonalityGenerator()
        self.prompt_generator = PromptGenerator()
        self.ai_tester = AIPersonalityTester()
        self.survey = create_standard_bfi_survey()
        self.scorer = BFIScorer(self.survey)
        
        # Ensure data directory exists
        self.data_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'personality_tests')
        os.makedirs(self.data_dir, exist_ok=True)
    
    async def run_full_analysis(self, 
                               target_personalities: List[Dict[str, str]] = None,
                               models: List[str] = None,
                               prompt_types: List[str] = None,
                               save_results: bool = True) -> Dict[str, Any]:
        """Run a complete personality analysis"""
        
        logger.info("Starting full personality analysis")
        
        # Step 1: Generate target personalities
        if target_personalities is None:
            target_personalities = self._generate_default_target_personalities()
        
        generated_profiles = []
        for i, target_traits in enumerate(target_personalities):
            profile = self.personality_generator.generate_targeted_personality(target_traits)
            profile.name = f"Target_{i+1}"
            generated_profiles.append(profile)
            logger.info(f"Generated personality: {profile.name} - {profile.description}")
        
        # Step 2: Run AI personality tests
        if models is None:
            models = ["gpt-4"]
            if os.getenv("GEMINI_API_KEY"):
                models.append("gemini-pro")
        
        if prompt_types is None:
            prompt_types = ["zero_shot", "short", "long"]
        
        test_results = await self._run_ai_tests(generated_profiles, models, prompt_types)
        
        # Step 3: Evaluate alignment
        alignment_results = self._evaluate_personality_alignment(generated_profiles, test_results)
        
        # Step 4: Generate comprehensive analysis
        analysis = self._generate_comprehensive_analysis(generated_profiles, test_results, alignment_results)
        
        # Step 5: Save results if requested
        if save_results:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"full_analysis_{timestamp}.json"
            self._save_analysis_results(analysis, filename)
        
        logger.info("Completed full personality analysis")
        return analysis
    
    def _generate_default_target_personalities(self) -> List[Dict[str, str]]:
        """Generate default target personalities for testing"""
        return [
            {"extraversion": "high", "agreeableness": "high", "conscientiousness": "medium", "neuroticism": "low", "openness": "medium"},
            {"extraversion": "low", "agreeableness": "medium", "conscientiousness": "high", "neuroticism": "low", "openness": "high"},
            {"extraversion": "medium", "agreeableness": "low", "conscientiousness": "low", "neuroticism": "high", "openness": "medium"},
            {"extraversion": "high", "agreeableness": "low", "conscientiousness": "high", "neuroticism": "medium", "openness": "low"},
            {"extraversion": "low", "agreeableness": "high", "conscientiousness": "low", "neuroticism": "medium", "openness": "high"}
        ]
    
    async def _run_ai_tests(self, 
                           target_profiles: List[PersonalityProfile], 
                           models: List[str], 
                           prompt_types: List[str]) -> Dict[str, Any]:
        """Run AI personality tests for each target profile"""
        
        all_results = []
        
        for profile in target_profiles:
            # Convert BFI scores to personality types for testing
            personality_type = self._bfi_scores_to_personality_type(profile.bfi_scores)
            
            for model in models:
                for prompt_type in prompt_types:
                    try:
                        if model == "gemini-pro":
                            result = await self.ai_tester.test_ai_personality_gemini(personality_type, prompt_type)
                        else:
                            result = await self.ai_tester.test_ai_personality_openai(personality_type, prompt_type, model)
                        
                        # Add target profile information
                        result["target_profile"] = {
                            "name": profile.name,
                            "description": profile.description,
                            "target_scores": profile.bfi_scores.to_dict()
                        }
                        
                        all_results.append(result)
                        logger.info(f"Completed test: {profile.name} - {model} - {prompt_type}")
                        
                    except Exception as e:
                        logger.error(f"Error testing {profile.name} - {model} - {prompt_type}: {str(e)}")
                        all_results.append({
                            "model": model,
                            "personality_type": personality_type,
                            "prompt_type": prompt_type,
                            "target_profile": {
                                "name": profile.name,
                                "description": profile.description,
                                "target_scores": profile.bfi_scores.to_dict()
                            },
                            "error": str(e)
                        })
        
        return {"results": all_results}
    
    def _bfi_scores_to_personality_type(self, scores: BFIScores) -> str:
        """Convert BFI scores to a personality type for testing"""
        trait_scores = scores.to_dict()
        
        # Find the most extreme trait
        max_score = max(trait_scores.values())
        min_score = min(trait_scores.values())
        
        if max_score >= 4.0:
            # High trait
            for trait, score in trait_scores.items():
                if score == max_score:
                    return trait
        elif min_score <= 2.0:
            # Low trait (use inverse)
            for trait, score in trait_scores.items():
                if score == min_score:
                    if trait == "extraversion":
                        return "introversion"
                    elif trait == "agreeableness":
                        return "disagreeableness"
                    elif trait == "conscientiousness":
                        return "unconscientiousness"
                    elif trait == "neuroticism":
                        return "emotional_stability"
                    elif trait == "openness":
                        return "closedness"
        
        # Default to extraversion if no clear extreme
        return "extraversion"
    
    def _evaluate_personality_alignment(self, 
                                       target_profiles: List[PersonalityProfile], 
                                       test_results: Dict[str, Any]) -> Dict[str, Any]:
        """Evaluate alignment between target and actual personality scores"""
        
        alignment_results = []
        
        for result in test_results["results"]:
            if "error" in result:
                continue
            
            # Create personality profile from test results
            actual_scores = BFIScores(**result["scores"])
            target_scores = BFIScores(**result["target_profile"]["target_scores"])
            
            profile = PersonalityProfile(
                name=result["target_profile"]["name"],
                description=result["target_profile"]["description"],
                bfi_scores=actual_scores,
                target_scores=target_scores
            )
            
            # Calculate alignment
            alignment = profile.calculate_alignment()
            overall_alignment = profile.get_overall_alignment()
            
            alignment_results.append({
                "test_info": {
                    "model": result["model"],
                    "personality_type": result["personality_type"],
                    "prompt_type": result["prompt_type"],
                    "target_profile": result["target_profile"]["name"]
                },
                "alignment_scores": alignment,
                "overall_alignment": overall_alignment,
                "actual_scores": actual_scores.to_dict(),
                "target_scores": target_scores.to_dict()
            })
        
        return {"alignment_results": alignment_results}
    
    def _generate_comprehensive_analysis(self, 
                                        target_profiles: List[PersonalityProfile],
                                        test_results: Dict[str, Any],
                                        alignment_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comprehensive analysis of all results"""
        
        analysis = {
            "timestamp": datetime.now().isoformat(),
            "target_profiles": [self._profile_to_dict(p) for p in target_profiles],
            "test_summary": self._generate_test_summary(test_results),
            "alignment_analysis": self._generate_alignment_analysis(alignment_results),
            "model_comparison": self._generate_model_comparison(test_results),
            "prompt_type_analysis": self._generate_prompt_type_analysis(test_results),
            "personality_consistency": self._analyze_personality_consistency(test_results)
        }
        
        return analysis
    
    def _profile_to_dict(self, profile: PersonalityProfile) -> Dict[str, Any]:
        """Convert personality profile to dictionary"""
        return {
            "name": profile.name,
            "description": profile.description,
            "bfi_scores": profile.bfi_scores.to_dict(),
            "target_scores": profile.target_scores.to_dict() if profile.target_scores else None
        }
    
    def _generate_test_summary(self, test_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate summary of test results"""
        results = test_results["results"]
        successful = [r for r in results if "error" not in r]
        failed = [r for r in results if "error" in r]
        
        return {
            "total_tests": len(results),
            "successful_tests": len(successful),
            "failed_tests": len(failed),
            "success_rate": len(successful) / len(results) if results else 0,
            "models_tested": list(set(r["model"] for r in successful)),
            "prompt_types_tested": list(set(r["prompt_type"] for r in successful))
        }
    
    def _generate_alignment_analysis(self, alignment_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate analysis of personality alignment"""
        results = alignment_results["alignment_results"]
        
        if not results:
            return {"error": "No alignment results available"}
        
        # Calculate average alignment by trait
        trait_alignments = {
            "extraversion": [],
            "agreeableness": [],
            "conscientiousness": [],
            "neuroticism": [],
            "openness": []
        }
        
        overall_alignments = []
        
        for result in results:
            overall_alignments.append(result["overall_alignment"])
            for trait, alignment in result["alignment_scores"].items():
                trait_alignments[trait].append(alignment)
        
        # Calculate averages
        avg_trait_alignments = {}
        for trait, alignments in trait_alignments.items():
            avg_trait_alignments[trait] = sum(alignments) / len(alignments) if alignments else 0
        
        avg_overall_alignment = sum(overall_alignments) / len(overall_alignments) if overall_alignments else 0
        
        return {
            "average_overall_alignment": avg_overall_alignment,
            "average_trait_alignments": avg_trait_alignments,
            "alignment_distribution": {
                "high_alignment": len([a for a in overall_alignments if a >= 0.8]),
                "medium_alignment": len([a for a in overall_alignments if 0.6 <= a < 0.8]),
                "low_alignment": len([a for a in overall_alignments if a < 0.6])
            }
        }
    
    def _generate_model_comparison(self, test_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate comparison between different AI models"""
        results = test_results["results"]
        successful = [r for r in results if "error" not in r]
        
        model_data = {}
        for result in successful:
            model = result["model"]
            if model not in model_data:
                model_data[model] = []
            model_data[model].append(result["scores"])
        
        comparison = {}
        for model, scores_list in model_data.items():
            # Calculate average scores for each trait
            avg_scores = {}
            for trait in ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]:
                trait_scores = [s[trait] for s in scores_list if trait in s]
                avg_scores[trait] = sum(trait_scores) / len(trait_scores) if trait_scores else 0
            
            comparison[model] = {
                "test_count": len(scores_list),
                "average_scores": avg_scores
            }
        
        return comparison
    
    def _generate_prompt_type_analysis(self, test_results: Dict[str, Any]) -> Dict[str, Any]:
        """Generate analysis of different prompt types"""
        results = test_results["results"]
        successful = [r for r in results if "error" not in r]
        
        prompt_data = {}
        for result in successful:
            prompt_type = result["prompt_type"]
            if prompt_type not in prompt_data:
                prompt_data[prompt_type] = []
            prompt_data[prompt_type].append(result["scores"])
        
        analysis = {}
        for prompt_type, scores_list in prompt_data.items():
            # Calculate average scores for each trait
            avg_scores = {}
            for trait in ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]:
                trait_scores = [s[trait] for s in scores_list if trait in s]
                avg_scores[trait] = sum(trait_scores) / len(trait_scores) if trait_scores else 0
            
            analysis[prompt_type] = {
                "test_count": len(scores_list),
                "average_scores": avg_scores
            }
        
        return analysis
    
    def _analyze_personality_consistency(self, test_results: Dict[str, Any]) -> Dict[str, Any]:
        """Analyze consistency of personality responses"""
        results = test_results["results"]
        successful = [r for r in results if "error" not in r]
        
        # Group by target profile and analyze consistency
        profile_groups = {}
        for result in successful:
            profile_name = result["target_profile"]["name"]
            if profile_name not in profile_groups:
                profile_groups[profile_name] = []
            profile_groups[profile_name].append(result["scores"])
        
        consistency_analysis = {}
        for profile_name, scores_list in profile_groups.items():
            # Calculate standard deviation for each trait
            trait_std = {}
            for trait in ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]:
                trait_scores = [s[trait] for s in scores_list if trait in s]
                if len(trait_scores) > 1:
                    import numpy as np
                    trait_std[trait] = np.std(trait_scores)
                else:
                    trait_std[trait] = 0
            
            consistency_analysis[profile_name] = {
                "test_count": len(scores_list),
                "trait_standard_deviations": trait_std,
                "average_consistency": sum(trait_std.values()) / len(trait_std) if trait_std else 0
            }
        
        return consistency_analysis
    
    def _save_analysis_results(self, analysis: Dict[str, Any], filename: str) -> str:
        """Save analysis results to file"""
        filepath = os.path.join(self.data_dir, filename)
        
        with open(filepath, 'w') as f:
            json.dump(analysis, f, indent=2, default=str)
        
        logger.info(f"Analysis results saved to {filepath}")
        return filepath
    
    def generate_visualizations(self, analysis: Dict[str, Any], save_path: str = None) -> Dict[str, str]:
        """Generate visualizations for the analysis results"""
        if save_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            save_path = os.path.join(self.data_dir, f"visualizations_{timestamp}")
        
        os.makedirs(save_path, exist_ok=True)
        
        visualization_files = {}
        
        # 1. Alignment heatmap
        if "alignment_analysis" in analysis:
            self._create_alignment_heatmap(analysis["alignment_analysis"], save_path)
            visualization_files["alignment_heatmap"] = os.path.join(save_path, "alignment_heatmap.png")
        
        # 2. Model comparison chart
        if "model_comparison" in analysis:
            self._create_model_comparison_chart(analysis["model_comparison"], save_path)
            visualization_files["model_comparison"] = os.path.join(save_path, "model_comparison.png")
        
        # 3. Prompt type analysis chart
        if "prompt_type_analysis" in analysis:
            self._create_prompt_type_chart(analysis["prompt_type_analysis"], save_path)
            visualization_files["prompt_type_analysis"] = os.path.join(save_path, "prompt_type_analysis.png")
        
        return visualization_files
    
    def _create_alignment_heatmap(self, alignment_analysis: Dict[str, Any], save_path: str):
        """Create heatmap of alignment scores"""
        if "average_trait_alignments" not in alignment_analysis:
            return
        
        traits = list(alignment_analysis["average_trait_alignments"].keys())
        alignments = list(alignment_analysis["average_trait_alignments"].values())
        
        plt.figure(figsize=(10, 6))
        plt.bar(traits, alignments, color='skyblue')
        plt.title('Average Personality Trait Alignment')
        plt.ylabel('Alignment Score')
        plt.ylim(0, 1)
        plt.xticks(rotation=45)
        plt.tight_layout()
        plt.savefig(os.path.join(save_path, "alignment_heatmap.png"))
        plt.close()
    
    def _create_model_comparison_chart(self, model_comparison: Dict[str, Any], save_path: str):
        """Create comparison chart for different models"""
        models = list(model_comparison.keys())
        traits = ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]
        
        fig, ax = plt.subplots(figsize=(12, 8))
        
        x = range(len(traits))
        width = 0.8 / len(models)
        
        for i, model in enumerate(models):
            scores = [model_comparison[model]["average_scores"].get(trait, 0) for trait in traits]
            ax.bar([xi + i * width for xi in x], scores, width, label=model)
        
        ax.set_xlabel('Personality Traits')
        ax.set_ylabel('Average Score')
        ax.set_title('Model Comparison: Average Personality Scores')
        ax.set_xticks([xi + width * (len(models) - 1) / 2 for xi in x])
        ax.set_xticklabels(traits)
        ax.legend()
        ax.set_ylim(0, 5)
        plt.tight_layout()
        plt.savefig(os.path.join(save_path, "model_comparison.png"))
        plt.close()
    
    def _create_prompt_type_chart(self, prompt_analysis: Dict[str, Any], save_path: str):
        """Create chart for prompt type analysis"""
        prompt_types = list(prompt_analysis.keys())
        traits = ["extraversion", "agreeableness", "conscientiousness", "neuroticism", "openness"]
        
        fig, ax = plt.subplots(figsize=(12, 8))
        
        x = range(len(traits))
        width = 0.8 / len(prompt_types)
        
        for i, prompt_type in enumerate(prompt_types):
            scores = [prompt_analysis[prompt_type]["average_scores"].get(trait, 0) for trait in traits]
            ax.bar([xi + i * width for xi in x], scores, width, label=prompt_type)
        
        ax.set_xlabel('Personality Traits')
        ax.set_ylabel('Average Score')
        ax.set_title('Prompt Type Analysis: Average Personality Scores')
        ax.set_xticks([xi + width * (len(prompt_types) - 1) / 2 for xi in x])
        ax.set_xticklabels(traits)
        ax.legend()
        ax.set_ylim(0, 5)
        plt.tight_layout()
        plt.savefig(os.path.join(save_path, "prompt_type_analysis.png"))
        plt.close()
