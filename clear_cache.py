#!/usr/bin/env python3
"""
Script to clear the document analyzer cache and enable debug mode.
"""

import os
import logging
from utils.llm_cache import LLMCache
import argparse

# Set up logging
logging.basicConfig(level=logging.INFO, 
                   format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def main():
    parser = argparse.ArgumentParser(description='Clear LLM cache and manage debug mode')
    parser.add_argument('--clear-all', action='store_true', help='Clear all cache files')
    parser.add_argument('--clear-document', action='store_true', help='Clear only document analyzer cache')
    parser.add_argument('--enable-debug', action='store_true', help='Enable debug mode for document analyzer')
    parser.add_argument('--disable-debug', action='store_true', help='Disable debug mode for document analyzer')
    
    args = parser.parse_args()
    
    if args.clear_all:
        logger.info("Clearing all cache files...")
        cache = LLMCache()
        cache.clear_cache()
        logger.info("All cache files cleared.")
    
    if args.clear_document:
        logger.info("Clearing document analyzer cache...")
        cache = LLMCache(cache_dir="cache/document_analyzer")
        cache.clear_cache()
        logger.info("Document analyzer cache cleared.")
    
    if args.enable_debug:
        logger.info("Enabling debug mode for document analyzer...")
        os.environ['DOCUMENT_ANALYZER_DEBUG'] = 'true'
        logger.info("Debug mode enabled. This will only affect the current session.")
        logger.info("To make it permanent, add 'export DOCUMENT_ANALYZER_DEBUG=true' to your shell profile.")
    
    if args.disable_debug:
        logger.info("Disabling debug mode for document analyzer...")
        os.environ['DOCUMENT_ANALYZER_DEBUG'] = 'false'
        logger.info("Debug mode disabled.")
    
    if not any([args.clear_all, args.clear_document, args.enable_debug, args.disable_debug]):
        parser.print_help()

if __name__ == "__main__":
    main() 