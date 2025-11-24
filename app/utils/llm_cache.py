import os
import json
from typing import List, Dict, Optional
import hashlib
from pathlib import Path
from langchain_openai import ChatOpenAI
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_community.cache import SQLiteCache
from langchain.globals import set_llm_cache
import sqlite3
from datetime import datetime
import logging
from langchain.schema import HumanMessage, SystemMessage, AIMessage
from gevent.lock import BoundedSemaphore

logger = logging.getLogger(__name__)

class LLMCache:
    def __init__(self, cache_dir: str = "cache", default_model: str = "gemini"):
        """Initialize LLM cache with support for both OpenAI and Gemini models
        
        Both OpenAI (GPT-4) and Google Gemini models are fully supported. You can
        switch between them per request using the model parameter in generate_response().
        
        Args:
            cache_dir: Directory for cache files
            default_model: Default model to use ("gemini" or "openai"). Defaults to "gemini"
        """
        self.cache_dir = Path(__file__).parent.parent / cache_dir
        self.cache_dir.mkdir(exist_ok=True)
        self.file_lock = BoundedSemaphore(1)
        self.default_model = default_model
        
        # Initialize LangChain cache
        cache_path = self.cache_dir / "langchain.db"
        set_llm_cache(SQLiteCache(database_path=str(cache_path)))
        
        # Initialize default chat model (Gemini by default, falls back to OpenAI if API key not set)
        self.chat = self._create_chat_model(default_model, temperature=0.7)
        # Update default_model if fallback occurred
        if default_model == "gemini" and not os.getenv("GOOGLE_API_KEY"):
            self.default_model = "openai"
    
    def _create_chat_model(self, model: str, temperature: float = 0.7, max_tokens: Optional[int] = None):
        """Create a chat model instance for the specified provider
        
        Supports both OpenAI (GPT-4) and Google Gemini models. Automatically falls back
        to OpenAI if Gemini API key is not set.
        
        Args:
            model: Model provider ("gemini" or "openai")
            temperature: Temperature for response generation
            max_tokens: Maximum tokens (only used for OpenAI)
            
        Returns:
            Chat model instance (ChatGoogleGenerativeAI or ChatOpenAI)
        """
        if model == "gemini":
            google_api_key = os.getenv("GOOGLE_API_KEY")
            if not google_api_key:
                logger.warning("GOOGLE_API_KEY not set. Falling back to OpenAI.")
                return self._create_chat_model("openai", temperature, max_tokens)
            else:
                return ChatGoogleGenerativeAI(
                    model="gemini-2.5-flash-lite",
                    temperature=temperature,
                    google_api_key=google_api_key
                )
        else:  # openai
            openai_api_key = os.getenv("OPENAI_API_KEY")
            if not openai_api_key:
                raise ValueError("OPENAI_API_KEY environment variable is not set. Cannot use OpenAI model.")
            return ChatOpenAI(
                model_name="gpt-4",
                temperature=temperature,
                max_tokens=max_tokens,
                cache=SQLiteCache(database_path=str(self.cache_dir / "sqlite_cache.db"))
            )
    
    def _get_cache_key(self, messages: List[Dict]) -> str:
        """Generate a cache key from messages"""
        message_str = json.dumps(messages, sort_keys=True)
        return hashlib.md5(message_str.encode()).hexdigest()[:8]
    
    def get_cached_response(self, messages: List[Dict], cache_type: str = "response") -> Optional[str]:
        """Get cached response if available"""
        cache_key = self._get_cache_key(messages)
        cache_file = self.cache_dir / f"{cache_type}_{cache_key}.json"
        
        with self.file_lock:
            if cache_file.exists():
                try:
                    with open(cache_file, 'r') as f:
                        cache_data = json.load(f)
                    logger.info(f"Cache hit for key: {cache_key}...")
                    return cache_data['response']
                except Exception as e:
                    logger.error(f"Error reading cache: {str(e)}")
                    return None
        return None
    
    def cache_response(self, messages: List[Dict], response: str, cache_type: str = "response") -> None:
        """Cache a response"""
        cache_key = self._get_cache_key(messages)
        cache_file = self.cache_dir / f"{cache_type}_{cache_key}.json"
        
        with self.file_lock:
            try:
                cache_data = {
                    'timestamp': datetime.now().isoformat(),
                    'messages': messages,
                    'response': response,
                    'cache_type': cache_type
                }
                with open(cache_file, 'w') as f:
                    json.dump(cache_data, f, indent=2)
                logger.info(f"Cached response for key: {cache_key}...")
            except Exception as e:
                logger.error(f"Error caching response: {str(e)}")
    
    def generate_response(self, messages: List[Dict], cache_type: str = "default", temperature: float = 0.7, max_tokens: int = None, model: Optional[str] = None) -> Optional[str]:
        """Generate a response using the LLM with caching
        
        Supports both OpenAI (GPT-4) and Google Gemini models. The model can be specified
        per request or will use the default model set during initialization.
        
        Args:
            messages: List of message dictionaries with 'role' and 'content' keys
            cache_type: Type of cache to use
            temperature: Temperature for response generation
            max_tokens: Maximum tokens for response (only used for OpenAI models)
            model: Model provider to use ("gemini" or "openai"). If None, uses default_model
            
        Returns:
            Generated response string, or None if an error occurred
        """
        try:
            # Generate cache key (include model in cache key to avoid cross-model cache hits)
            model_to_use = model if model is not None else self.default_model
            cache_key = self._get_cache_key(messages + [{"model": model_to_use}])
            cache_file = self.cache_dir / f"{cache_type}_{cache_key}.json"
            
            # Check cache
            with self.file_lock:
                if cache_file.exists():
                    logger.info(f"Cache hit for key: {cache_key} (model: {model_to_use})...")
                    with open(cache_file, 'r') as f:
                        return json.load(f)['response']
            
            # Convert to LangChain messages format
            langchain_messages = [
                {"role": msg["role"], "content": msg["content"]} 
                for msg in messages
            ]
            
            # Create chat model with specified parameters
            chat = self._create_chat_model(model_to_use, temperature, max_tokens)
            
            # Generate response
            logger.info(f"Generating response using {model_to_use} model...")
            response = chat.invoke(langchain_messages).content
            
            # Cache response
            with self.file_lock:
                with open(cache_file, 'w') as f:
                    json.dump({
                        'messages': messages,
                        'response': response,
                        'parameters': {
                            'temperature': temperature,
                            'max_tokens': max_tokens,
                            'model': model_to_use
                        }
                    }, f)
                logger.info(f"Cached response for key: {cache_key} (model: {model_to_use})...")
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response with {model_to_use}: {str(e)}", exc_info=True)
            return None

