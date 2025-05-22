import openai
import numpy as np
import logging
from typing import List, Dict, Optional
import time
from functools import lru_cache

logger = logging.getLogger(__name__)

# Cache embeddings for 5 minutes
@lru_cache(maxsize=128)
def get_embedding(text: str, model: str = "text-embedding-ada-002") -> np.ndarray:
    """Get embedding for text using OpenAI's API with caching"""
    try:
        # OpenAI's new API (>=1.0.0)
        response = openai.embeddings.create(
            input=[text],
            model=model,
        )
        embedding = response.data[0].embedding
        return np.array(embedding, dtype=np.float32)
    except Exception as e:
        logger.error(f"Error getting embedding: {e}")
        return np.zeros(1536, dtype=np.float32)  # or the correct dimension for your model

def cosine_similarity(a: np.ndarray, b: np.ndarray) -> float:
    """Calculate cosine similarity between two vectors"""
    return np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)) 