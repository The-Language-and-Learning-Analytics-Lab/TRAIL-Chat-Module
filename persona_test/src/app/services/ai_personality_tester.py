import os
import json
import logging
import re
from typing import Dict, Any, Literal
from openai import OpenAI
from google import genai
from google.genai import types
from anthropic import Anthropic
from ..models.bfi_models import create_standard_bfi_survey, BFIScorer

logger = logging.getLogger(__name__)

class APIClient:
    """Generic API client for different AI providers"""
    
    def __init__(self):
        self.openai_client = None
        self.gemini_client = None
        self.xai_client = None
        self.anthropic_client = None
        self._initialize_clients()
    
    def _initialize_clients(self):
        """Initialize OpenAI, Gemini, xAI (Grok), and Anthropic clients"""
        # Initialize OpenAI client
        openai_key = os.getenv("OPENAI_API_KEY")
        if openai_key:
            self.openai_client = OpenAI(api_key=openai_key)
        else:
            logger.warning("OpenAI API key not found. OpenAI functionality will be disabled.")
        
        # Initialize Gemini client
        gemini_key = os.getenv("GOOGLE_API_KEY")
        if gemini_key:
            self.gemini_client = genai.Client(api_key=gemini_key)
        else:
            logger.warning("Google API key not found. Gemini functionality will be disabled.")
        
        # Initialize xAI (Grok) client
        xai_key = os.getenv("XAI_API_KEY")
        if xai_key:
            self.xai_client = OpenAI(
                api_key=xai_key,
                base_url="https://api.x.ai/v1",
            )
        else:
            logger.warning("xAI API key not found. Grok functionality will be disabled.")
        
        # Initialize Anthropic client
        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        if anthropic_key:
            self.anthropic_client = Anthropic(api_key=anthropic_key)
        else:
            logger.warning("Anthropic API key not found. Claude functionality will be disabled.")
        
        if not self.openai_client and not self.gemini_client and not self.xai_client and not self.anthropic_client:
            raise ValueError("No API keys found. Please set either OPENAI_API_KEY, GOOGLE_API_KEY, XAI_API_KEY, or ANTHROPIC_API_KEY environment variable.")
    
    async def generate_content(
        self, 
        system_prompt: str, 
        user_prompt: str, 
        provider: Literal["openai", "gemini", "xai", "anthropic"], 
        model: str
    ) -> str:
        """
        Generate content using the specified API provider
        
        Args:
            system_prompt: System instruction/prompt
            user_prompt: User message/prompt
            provider: API provider ("openai", "gemini", "xai", or "anthropic")
            model: Model name to use
            
        Returns:
            Generated text response
        """
        if provider == "openai":
            if not self.openai_client:
                raise ValueError("OpenAI client not initialized. Please set OPENAI_API_KEY environment variable.")
            
            response = self.openai_client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
            )
            return response.choices[0].message.content.strip()
            
        elif provider == "gemini":
            if not self.gemini_client:
                raise ValueError("Gemini client not initialized. Please set GOOGLE_API_KEY environment variable.")
            
            response = self.gemini_client.models.generate_content(
                model=model,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt
                ),
                contents=user_prompt
            )
            return response.text.strip()
            
        elif provider == "xai":
            if not self.xai_client:
                raise ValueError("xAI client not initialized. Please set XAI_API_KEY environment variable.")
            
            response = self.xai_client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
            )
            return response.choices[0].message.content.strip()
            
        elif provider == "anthropic":
            if not self.anthropic_client:
                raise ValueError("Anthropic client not initialized. Please set ANTHROPIC_API_KEY environment variable.")
            
            response = self.anthropic_client.messages.create(
                model=model,
                max_tokens=4096,  # Use a high value to effectively make it unlimited
                system=system_prompt,
                messages=[
                    {"role": "user", "content": user_prompt}
                ],
            )
            return response.content[0].text.strip()
            
        else:
            raise ValueError(f"Unsupported provider: {provider}. Supported providers: openai, gemini, xai, anthropic")

class AIPersonalityTester:
    """Tests AI agents with different personalities using the BFI survey"""
    
    def __init__(self):
        self.survey = create_standard_bfi_survey()
        self.scorer = BFIScorer(self.survey)
        self.api_client = APIClient()
        
    def create_bfi_survey_prompt(self) -> str:
        """Create a prompt for the BFI survey"""
        survey_prompt = f"""Please answer each question honestly based on how you would typically behave or think.

For each question, respond with ONLY a number from 1 to 5, where:
1 = Disagree strongly
2 = Disagree a little
3 = Neither agree nor disagree
4 = Agree a little
5 = Agree strongly

Please provide your answers as a comma-separated list of numbers (1-5), one for each question, in order."""
        
        return survey_prompt
    
    async def test_ai_personality(self, personality_prompt: str, model: str = None, provider: str = "openai") -> Dict[str, Any]:
        # Set default model based on provider if none specified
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
                model = "gpt-4o"  # fallback default
        # Create survey prompt (user instructions)
        survey_prompt = self.create_bfi_survey_prompt()
        
        # Get all questions
        questions = self.survey.questions
        
        # Create the full user prompt
        full_user_prompt = survey_prompt + "\n\n"
        for i, question in enumerate(questions, 1):
            full_user_prompt += f"{i}. {question.question_text}\n"
        
        full_user_prompt += f"\n\nProvide your answers as: 1,2,3,4,5,1,2,3,4,5,... ({len(questions)} numbers total)"
        
        # Create system prompt with personality
        system_prompt = f"{personality_prompt}\n\nAnswer honestly and consistently."
        
        try:
            # Get response from API
            response_text = await self.api_client.generate_content(
                system_prompt=system_prompt,
                user_prompt=full_user_prompt,
                provider=provider,
                model=model
            )
            
            # Parse the response
            answers = self._parse_survey_response(response_text, len(questions))
            
            # Score the responses
            scores = self.scorer.score_responses(answers)
            
            return {
                "model": model,
                "provider": provider,
                "personality_prompt": personality_prompt,
                "answers": answers,
                "scores": scores.to_dict(),
                "raw_response": response_text
            }
            
        except Exception as e:
            logger.error(f"Error testing AI personality with {provider}: {str(e)}")
            raise

    async def test_ai_personality_gemini(self, personality_prompt: str, model: str = "gemini-2.5-pro") -> Dict[str, Any]:
        """Test an AI personality using Gemini models (deprecated - use test_ai_personality with provider='gemini')"""
        logger.warning("test_ai_personality_gemini is deprecated. Use test_ai_personality with provider='gemini' instead.")
        return await self.test_ai_personality(personality_prompt, model, "gemini")
    
    async def test_ai_personality_grok(self, personality_prompt: str, model: str = "grok-3") -> Dict[str, Any]:
        """Test an AI personality using Grok models (deprecated - use test_ai_personality with provider='xai' instead)"""
        logger.warning("test_ai_personality_grok is deprecated. Use test_ai_personality with provider='xai' instead.")
        return await self.test_ai_personality(personality_prompt, model, "xai")
    
    async def test_ai_personality_anthropic(self, personality_prompt: str, model: str = "claude-3-7-sonnet-latest") -> Dict[str, Any]:
        """Test an AI personality using Anthropic models (deprecated - use test_ai_personality with provider='anthropic' instead)"""
        logger.warning("test_ai_personality_anthropic is deprecated. Use test_ai_personality with provider='anthropic' instead.")
        return await self.test_ai_personality(personality_prompt, model, "anthropic")
    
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
