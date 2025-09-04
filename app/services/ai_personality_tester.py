import os
import json
import logging
import re
from typing import Dict, Any
from openai import OpenAI
from ..models.bfi_models import create_standard_bfi_survey, BFIScorer

logger = logging.getLogger(__name__)

class AIPersonalityTester:
    """Tests AI agents with different personalities using the BFI survey"""
    
    def __init__(self):
        self.survey = create_standard_bfi_survey()
        self.scorer = BFIScorer(self.survey)
        self.openai_client = None
        
        # Initialize OpenAI client
        self._initialize_client()
    
    def _initialize_client(self):
        """Initialize OpenAI client"""
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            self.openai_client = OpenAI(api_key=openai_key)
        else:
            raise ValueError("OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
    
    def create_bfi_survey_prompt(self, personality_prompt: str = "") -> str:
        """Create a prompt for the BFI survey"""
        survey_prompt = f"""You are taking a personality test. Please answer each question honestly based on how you would typically behave or think.

{personality_prompt}

For each question, respond with ONLY a number from 1 to 5, where:
1 = Disagree strongly
2 = Disagree a little
3 = Neither agree nor disagree
4 = Agree a little
5 = Agree strongly

Please provide your answers as a comma-separated list of numbers (1-5), one for each question, in order."""
        
        return survey_prompt
    
    async def test_ai_personality(self, personality_prompt: str, model: str = "gpt-4") -> Dict[str, Any]:
        """Test an AI personality using OpenAI models"""
        if not self.openai_client:
            raise ValueError("OpenAI client not initialized.")
        
        # Create survey prompt
        survey_prompt = self.create_bfi_survey_prompt(personality_prompt)
        
        # Get all questions
        questions = self.survey.questions
        
        # Create the full survey
        full_survey = survey_prompt + "\n\n"
        for i, question in enumerate(questions, 1):
            full_survey += f"{i}. {question.question_text}\n"
        
        full_survey += f"\n\nProvide your answers as: 1,2,3,4,5,1,2,3,4,5,... ({len(questions)} numbers total)"
        
        try:
            # Get response from OpenAI
            response = self.openai_client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": "You are taking a personality test. Answer honestly and consistently."},
                    {"role": "user", "content": full_survey}
                ],
                temperature=0.7,
                max_tokens=500
            )
            
            # Parse the response
            response_text = response.choices[0].message.content.strip()
            answers = self._parse_survey_response(response_text, len(questions))
            
            # Score the responses
            scores = self.scorer.score_responses(answers)
            
            return {
                "model": model,
                "personality_prompt": personality_prompt,
                "answers": answers,
                "scores": scores.to_dict(),
                "raw_response": response_text
            }
            
        except Exception as e:
            logger.error(f"Error testing AI personality: {str(e)}")
            raise
    
    def _parse_survey_response(self, response_text: str, expected_questions: int) -> Dict[str, int]:
        """Parse the AI's survey response into a dictionary of answers"""
        answers = {}
        
        # Extract numbers from the response
        numbers = re.findall(r'\b[1-5]\b', response_text)
        
        if len(numbers) != expected_questions:
            logger.warning(f"Expected {expected_questions} answers, got {len(numbers)}")
            logger.warning(f"Response text: {response_text[:200]}...")
            
            # Try alternative parsing methods
            # Look for comma-separated numbers
            if len(numbers) == 0:
                # Try to find numbers in different formats
                numbers = re.findall(r'[1-5]', response_text)
                logger.warning(f"Alternative parsing found {len(numbers)} numbers")
            
            # Pad with neutral answers (3) if we don't have enough
            while len(numbers) < expected_questions:
                numbers.append('3')
            # Truncate if we have too many
            numbers = numbers[:expected_questions]
        
        # Map answers to question IDs
        for i, (question, number) in enumerate(zip(self.survey.questions, numbers)):
            answers[question.question_id] = int(number)
        
        return answers
