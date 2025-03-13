"""
Document Analyzer Module

This module provides functionality to analyze collaborative documents and determine
when they should be referenced in AI responses. It also generates summaries of the
document content when needed.
"""

import logging
from typing import Dict, Any, Tuple, Optional
from utils.llm_cache import LLMCache
import os

logger = logging.getLogger(__name__)

# Enable debug mode via environment variable
DEBUG_MODE = os.environ.get('DOCUMENT_ANALYZER_DEBUG', 'false').lower() == 'true'

class DocumentAnalyzer:
    """
    Analyzes collaborative documents and determines when they should be referenced
    in AI responses. Also generates summaries of document content.
    
    Uses LLMCache for efficient caching of responses.
    """
    
    def __init__(self, api_key: str):
        """
        Initialize the DocumentAnalyzer with the OpenAI API key.
        
        Args:
            api_key: OpenAI API key for making requests
        """
        self.api_key = api_key
        self.llm_cache = LLMCache(cache_dir="cache/document_analyzer")
        logger.info("DocumentAnalyzer initialized")
        if DEBUG_MODE:
            logger.info("DocumentAnalyzer DEBUG MODE is ENABLED")
        
    def should_reference_document(self, message: str, document_content: str) -> Tuple[bool, Optional[str]]:
        """
        Determine if the document should be referenced based on the user's message.
        If yes, generate a summary of the relevant parts of the document.
        
        Args:
            message: The user's message
            document_content: The content of the collaborative document
            
        Returns:
            Tuple containing:
                - Boolean indicating whether to reference the document
                - Summary of relevant document content (if should reference is True)
        """
        if not document_content or not document_content.strip():
            logger.warning("Document content is empty, not referencing")
            return False, None
            
        # Log message and document length for debugging
        logger.info(f"Analyzing document relevance. Message length: {len(message)}, Document length: {len(document_content)}")
        
        if DEBUG_MODE:
            logger.debug(f"Message: {message[:100]}...")
            logger.debug(f"Document content: {document_content[:100]}...")
            
        try:
            # Create messages for the LLM to determine if document should be referenced
            prompt = f"""
            You are analyzing whether an AI assistant should reference a team's collaborative solution document when responding to a user message.
            
            CONTEXT:
            - You are part of a team working on a collaborative task
            - The team has a shared document where they're developing their solution
            - The AI assistant can reference this document when responding to user messages
            - It's better to reference the document when it might be helpful, even if you're not 100% sure
            - The goal is to provide the most helpful and contextually relevant response to the user
            
            User message: "{message}"
            
            Team solution document content:
            {document_content}
            
            Task: Analyze if the user's message is related to or could benefit from information in the team solution document.
            
            Guidelines for your decision (BE LENIENT - PREFER INCLUDING THE DOCUMENT):
            - If the user is asking about content in the document, answer YES
            - If the user is asking for information that appears in the document, answer YES
            - If the user's question could be better answered with context from the document, answer YES
            - If the document contains ANY information that might be relevant to the user's query, answer YES
            - If the document contains information that provides context or background for the user's query, answer YES
            - If you're unsure whether the document is relevant, answer YES
            - ONLY answer NO if the user's message is completely unrelated to the document content
            
            Remember: It's better to include the document reference when not needed than to miss including it when it would be helpful.
            
            YOU MUST FORMAT YOUR RESPONSE EXACTLY AS FOLLOWS:
            
            SHOULD_REFERENCE: [Yes/No]
            SUMMARY: [If you answered Yes, provide a full summary of the relevant parts of the document that relate to the user's message. If you answered No, leave this blank]
            
            Your response must begin with SHOULD_REFERENCE: followed by either Yes or No.
            """
            
            messages = [
                {"role": "system", "content": "You are an AI assistant that analyzes documents and determines their relevance to user queries. You tend to be inclusive rather than exclusive when determining relevance."},
                {"role": "user", "content": prompt}
            ]
            
            if DEBUG_MODE:
                logger.debug(f"Prompt sent to LLM: {prompt}")
            
            # Use LLMCache to generate response with caching
            result = self.llm_cache.generate_response(
                messages, 
                cache_type="document_relevance",
                temperature=0.1,  # Lower temperature for more consistent results
                max_tokens=800  # Increased token limit for more detailed summaries
            )
            print(result)
            
            if not result:
                logger.error("Failed to get response from LLMCache")
                return False, None
            
            if DEBUG_MODE:
                logger.debug(f"LLM response: {result}")
            
            # Parse the response
            should_reference = False
            summary = None
            
            # More robust parsing
            result_lower = result.lower()
            if "should_reference:" in result_lower:
                should_ref_line = [line for line in result.split('\n') if "SHOULD_REFERENCE:" in line.upper()][0]
                should_reference = "yes" in should_ref_line.lower()
                logger.info(f"Document reference decision from LLM: {should_reference}")
                
                if should_reference:
                    # Extract summary - look for everything after SUMMARY: tag
                    if "SUMMARY:" in result.upper():
                        summary_parts = result.split("SUMMARY:", 1)[1].strip()
                        summary = summary_parts
                        logger.info(f"Document summary extracted, length: {len(summary)}")
            else:
                # Fallback parsing if the format isn't followed - be more lenient here too
                should_reference = True  # Default to true if format isn't followed
                if "no" in result_lower and "not relevant" in result_lower and "unrelated" in result_lower:
                    # Only set to false if explicitly negative
                    should_reference = False
                
                logger.warning(f"LLM didn't follow the exact format. Fallback decision: {should_reference}")
                
                # Try to extract a summary if we decided to reference
                if should_reference and len(result) > 20:
                    # Just use the whole response as a summary if we can't parse it properly
                    summary = result
            
            # If we're still not sure, default to including the document
            if not should_reference and not summary:
                # Generate a generic summary as fallback
                summary = self.generate_document_summary(document_content)
                should_reference = True
                logger.info("Defaulting to referencing document with generic summary")
            
            return should_reference, summary
            
        except Exception as e:
            logger.error(f"Error in document analysis: {str(e)}", exc_info=True)
            # Default to not referencing the document in case of error
            return False, None
    
    def generate_document_summary(self, document_content: str) -> str:
        """
        Generate a comprehensive summary of the document content.
        
        Args:
            document_content: The content of the collaborative document
            
        Returns:
            A summary of the document content
        """
        if not document_content or not document_content.strip():
            return "The team solution document is empty."
            
        try:
            # Create messages for the LLM to summarize the document
            prompt = f"""
            Team solution document content:
            {document_content}
            
            Task: Create a comprehensive summary of the team solution document.
            
            Your summary should:
            1. Identify the main topics and key points in the document
            2. Highlight any decisions, conclusions, or solutions proposed
            3. Include important details, facts, or data mentioned
            4. Preserve the context and relationships between ideas
            5. Be informative enough that someone could understand the document's content from your summary
            
            The summary should be thorough but concise (200-300 words).
            """
            
            messages = [
                {"role": "system", "content": "You are an AI assistant that creates comprehensive and informative summaries of documents, capturing all key information."},
                {"role": "user", "content": prompt}
            ]
            
            if DEBUG_MODE:
                logger.debug(f"Summary prompt sent to LLM: {prompt[:100]}...")
            
            # Use LLMCache to generate response with caching
            summary = self.llm_cache.generate_response(
                messages, 
                cache_type="document_summary",
                temperature=0.2,  # Slightly lower temperature for more consistent summaries
                max_tokens=500  # Increased token limit for more comprehensive summaries
            )
            
            if not summary:
                logger.error("Failed to get summary from LLMCache")
                return "Unable to generate document summary due to an error."
                
            if DEBUG_MODE:
                logger.debug(f"Summary response from LLM: {summary}")
                
            return summary
            
        except Exception as e:
            logger.error(f"Error generating document summary: {str(e)}", exc_info=True)
            return "Unable to generate document summary due to an error." 