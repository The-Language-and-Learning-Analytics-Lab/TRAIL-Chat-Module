import os
import json
from typing import List, Dict, Optional
import hashlib
from pathlib import Path
from langchain_openai import ChatOpenAI
from langchain_community.cache import SQLiteCache
from langchain.globals import set_llm_cache
import sqlite3
from datetime import datetime
import logging
from langchain.schema import HumanMessage, SystemMessage, AIMessage
import shutil

logger = logging.getLogger(__name__)

class LLMCache:
    def __init__(self, cache_dir: str = "cache"):
        """Initialize LLM cache"""
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize LangChain cache
        cache_path = self.cache_dir / "langchain.db"
        set_llm_cache(SQLiteCache(database_path=str(cache_path)))
        
        # Initialize ChatOpenAI
        try:
            self.chat = ChatOpenAI(
                model_name="gpt-4",
                temperature=0.3,
                cache=SQLiteCache(database_path=str(self.cache_dir / "sqlite_cache.db"))
            )
            logger.info(f"LLMCache initialized with cache directory: {cache_dir}")
        except Exception as e:
            logger.error(f"Error initializing ChatOpenAI: {str(e)}", exc_info=True)
            # Still create the object, but log the error
    
    def _get_cache_key(self, messages: List[Dict]) -> str:
        """Generate a cache key from messages"""
        message_str = json.dumps(messages, sort_keys=True)
        return hashlib.md5(message_str.encode()).hexdigest()[:8]
    
    def get_cached_response(self, messages: List[Dict], cache_type: str = "response") -> Optional[str]:
        """Get cached response if available"""
        cache_key = self._get_cache_key(messages)
        cache_file = self.cache_dir / f"{cache_type}_{cache_key}.json"
        
        if cache_file.exists():
            try:
                with open(cache_file, 'r') as f:
                    cache_data = json.load(f)
                logger.info(f"Cache hit for key: {cache_key}...")
                return cache_data['response']
            except Exception as e:
                logger.error(f"Error reading cache: {str(e)}", exc_info=True)
                # If there's an error reading the cache, try to remove the corrupted file
                try:
                    cache_file.unlink()
                    logger.info(f"Removed corrupted cache file: {cache_file}")
                except Exception:
                    pass
                return None
        return None
    
    def cache_response(self, messages: List[Dict], response: str, cache_type: str = "response") -> None:
        """Cache a response"""
        cache_key = self._get_cache_key(messages)
        cache_file = self.cache_dir / f"{cache_type}_{cache_key}.json"
        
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
            logger.error(f"Error caching response: {str(e)}", exc_info=True)
    
    def generate_response(self, messages: List[Dict], cache_type: str = "default", temperature: float = 0.7, max_tokens: int = None) -> Optional[str]:
        """Generate a response using the LLM with caching"""
        try:
            # Generate cache key
            cache_key = self._get_cache_key(messages)
            cache_file = self.cache_dir / f"{cache_type}_{cache_key}.json"
            
            # Check cache
            if cache_file.exists():
                logger.info(f"Cache hit for key: {cache_key}...")
                try:
                    with open(cache_file, 'r') as f:
                        cached_data = json.load(f)
                    
                    # Check if the cached parameters match the requested parameters
                    cached_params = cached_data.get('parameters', {})
                    if (abs(cached_params.get('temperature', 0) - temperature) > 0.1 or
                        cached_params.get('max_tokens') != max_tokens):
                        logger.info(f"Cache parameters mismatch, regenerating response")
                    else:
                        return cached_data['response']
                except Exception as e:
                    logger.error(f"Error reading cache: {str(e)}", exc_info=True)
                    # If there's an error reading the cache, try to remove the corrupted file
                    try:
                        cache_file.unlink()
                        logger.info(f"Removed corrupted cache file: {cache_file}")
                    except Exception:
                        pass
            
            # Convert to LangChain messages format
            langchain_messages = []
            for msg in messages:
                if msg["role"] == "system":
                    langchain_messages.append(SystemMessage(content=msg["content"]))
                elif msg["role"] == "user":
                    langchain_messages.append(HumanMessage(content=msg["content"]))
                elif msg["role"] == "assistant":
                    langchain_messages.append(AIMessage(content=msg["content"]))
            
            # Create chat model with specified parameters
            chat = ChatOpenAI(
                model_name="gpt-4",
                temperature=temperature,
                max_tokens=max_tokens,
                cache=SQLiteCache(database_path=str(self.cache_dir / "sqlite_cache.db"))
            )
            
            # Generate response
            logger.info(f"Generating new response for key: {cache_key}...")
            response = chat.invoke(langchain_messages).content
            
            # Cache response
            with open(cache_file, 'w') as f:
                json.dump({
                    'messages': messages,
                    'response': response,
                    'parameters': {
                        'temperature': temperature,
                        'max_tokens': max_tokens
                    }
                }, f)
            logger.info(f"Cached response for key: {cache_key}...")
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating response: {str(e)}", exc_info=True)
            return None
    
    def clear_cache(self, cache_type: Optional[str] = None):
        """
        Clear the cache.
        
        Args:
            cache_type: If provided, only clear cache files of this type.
                        If None, clear all cache files.
        """
        try:
            if cache_type:
                # Only clear files of the specified type
                pattern = f"{cache_type}_*.json"
                for cache_file in self.cache_dir.glob(pattern):
                    cache_file.unlink()
                logger.info(f"Cleared cache files of type: {cache_type}")
            else:
                # Clear all cache files
                for cache_file in self.cache_dir.glob("*.json"):
                    cache_file.unlink()
                
                # Also clear the SQLite cache
                sqlite_cache = self.cache_dir / "sqlite_cache.db"
                if sqlite_cache.exists():
                    sqlite_cache.unlink()
                
                langchain_cache = self.cache_dir / "langchain.db"
                if langchain_cache.exists():
                    langchain_cache.unlink()
                
                logger.info("Cleared all cache files")
        except Exception as e:
            logger.error(f"Error clearing cache: {str(e)}", exc_info=True) 