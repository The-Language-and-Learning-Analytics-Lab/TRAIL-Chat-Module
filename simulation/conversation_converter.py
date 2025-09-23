"""
Utility script for converting conversations from different formats to CSV.

This script supports converting from:
- JSON conversation files
- Slack export formats
- Plain text conversations
- Custom conversation formats
"""

import csv
import json
import re
import time
from pathlib import Path
from typing import Dict, List, Any, Optional
import argparse
import logging

logger = logging.getLogger(__name__)

class ConversationConverter:
    """Base class for converting conversations to CSV format"""
    
    def __init__(self):
        self.output_format = {
            'timestamp': 'timestamp',
            'user_id': 'user_id', 
            'user_name': 'user_name',
            'content': 'content',
            'role': 'role'
        }
    
    def convert(self, input_path: str, output_path: str) -> bool:
        """Convert input file to CSV format"""
        raise NotImplementedError("Subclasses must implement convert method")
    
    def _write_csv(self, data: List[Dict], output_path: str) -> bool:
        """Write data to CSV file"""
        try:
            with open(output_path, 'w', newline='', encoding='utf-8') as file:
                if not data:
                    logger.warning("No data to write")
                    return False
                
                fieldnames = list(data[0].keys())
                writer = csv.DictWriter(file, fieldnames=fieldnames)
                writer.writeheader()
                writer.writerows(data)
            
            logger.info(f"Successfully wrote {len(data)} messages to {output_path}")
            return True
            
        except Exception as e:
            logger.error(f"Error writing CSV: {str(e)}")
            return False

class JsonConversationConverter(ConversationConverter):
    """Convert JSON conversation files to CSV"""
    
    def convert(self, input_path: str, output_path: str) -> bool:
        """Convert JSON conversation to CSV"""
        try:
            with open(input_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            
            if isinstance(data, list):
                messages = data
            elif isinstance(data, dict) and 'messages' in data:
                messages = data['messages']
            elif isinstance(data, dict) and 'conversation' in data:
                messages = data['conversation']
            else:
                logger.error("Unsupported JSON format")
                return False
            
            converted_data = []
            for i, msg in enumerate(messages):
                converted_msg = self._convert_message(msg, i)
                if converted_msg:
                    converted_data.append(converted_msg)
            
            return self._write_csv(converted_data, output_path)
            
        except Exception as e:
            logger.error(f"Error converting JSON: {str(e)}")
            return False
    
    def _convert_message(self, msg: Dict, index: int) -> Optional[Dict]:
        """Convert a single JSON message to CSV format"""
        try:
            # Handle different timestamp formats
            timestamp = self._extract_timestamp(msg, index)
            
            # Extract user information
            user_id = msg.get('user_id', msg.get('user', msg.get('sender', f'user_{index}')))
            user_name = msg.get('user_name', msg.get('name', msg.get('sender_name', f'User {index}')))
            
            # Extract content
            content = msg.get('content', msg.get('text', msg.get('message', '')))
            if not content:
                return None
            
            # Determine role
            role = msg.get('role', 'user')
            if user_id.lower() in ['assistant', 'ai', 'bot']:
                role = 'assistant'
            
            return {
                'timestamp': timestamp,
                'user_id': str(user_id),
                'user_name': str(user_name),
                'content': str(content),
                'role': role
            }
            
        except Exception as e:
            logger.warning(f"Error converting message {index}: {str(e)}")
            return None
    
    def _extract_timestamp(self, msg: Dict, index: int) -> float:
        """Extract timestamp from message, with fallback to current time"""
        # Try different timestamp fields
        for field in ['timestamp', 'ts', 'time', 'created_at', 'date']:
            if field in msg:
                try:
                    ts = msg[field]
                    if isinstance(ts, (int, float)):
                        return float(ts)
                    elif isinstance(ts, str):
                        # Try to parse various timestamp formats
                        import dateutil.parser
                        return dateutil.parser.parse(ts).timestamp()
                except:
                    continue
        
        # Fallback: use current time with offset
        return time.time() - (len(msg) - index) * 60  # 1 minute apart

class SlackConversationConverter(ConversationConverter):
    """Convert Slack export format to CSV"""
    
    def convert(self, input_path: str, output_path: str) -> bool:
        """Convert Slack export to CSV"""
        try:
            with open(input_path, 'r', encoding='utf-8') as file:
                data = json.load(file)
            
            if not isinstance(data, list):
                logger.error("Slack export should be a list of messages")
                return False
            
            converted_data = []
            for i, msg in enumerate(data):
                converted_msg = self._convert_slack_message(msg, i)
                if converted_msg:
                    converted_data.append(converted_msg)
            
            return self._write_csv(converted_data, output_path)
            
        except Exception as e:
            logger.error(f"Error converting Slack export: {str(e)}")
            return False
    
    def _convert_slack_message(self, msg: Dict, index: int) -> Optional[Dict]:
        """Convert a single Slack message to CSV format"""
        try:
            # Extract timestamp
            timestamp = float(msg.get('ts', time.time() - (len(msg) - index) * 60))
            
            # Extract user information
            user_id = msg.get('user', msg.get('bot_id', f'user_{index}'))
            user_name = msg.get('user_profile', {}).get('display_name', msg.get('username', f'User {index}'))
            
            # Extract content
            content = msg.get('text', '')
            if not content:
                return None
            
            # Determine role
            role = 'assistant' if 'bot_id' in msg else 'user'
            
            return {
                'timestamp': timestamp,
                'user_id': str(user_id),
                'user_name': str(user_name),
                'content': str(content),
                'role': role
            }
            
        except Exception as e:
            logger.warning(f"Error converting Slack message {index}: {str(e)}")
            return None

class TextConversationConverter(ConversationConverter):
    """Convert plain text conversations to CSV"""
    
    def convert(self, input_path: str, output_path: str) -> bool:
        """Convert plain text conversation to CSV"""
        try:
            with open(input_path, 'r', encoding='utf-8') as file:
                lines = file.readlines()
            
            converted_data = []
            current_time = time.time()
            
            for i, line in enumerate(lines):
                line = line.strip()
                if not line:
                    continue
                
                # Try to parse common conversation formats
                converted_msg = self._parse_text_line(line, i, current_time)
                if converted_msg:
                    converted_data.append(converted_msg)
                    current_time -= 60  # 1 minute apart
            
            return self._write_csv(converted_data, output_path)
            
        except Exception as e:
            logger.error(f"Error converting text: {str(e)}")
            return False
    
    def _parse_text_line(self, line: str, index: int, timestamp: float) -> Optional[Dict]:
        """Parse a single text line into a message"""
        # Common patterns for conversation lines
        patterns = [
            # "User: message" format
            r'^(\w+):\s*(.+)$',
            # "User - message" format  
            r'^(\w+)\s*-\s*(.+)$',
            # "User says: message" format
            r'^(\w+)\s+says?:\s*(.+)$',
            # Just assume it's a user message if no pattern matches
        ]
        
        for pattern in patterns:
            match = re.match(pattern, line)
            if match:
                user_name = match.group(1)
                content = match.group(2)
                break
        else:
            # No pattern matched, treat as generic user message
            user_name = f"User_{index}"
            content = line
        
        return {
            'timestamp': timestamp,
            'user_id': user_name.lower().replace(' ', '_'),
            'user_name': user_name,
            'content': content,
            'role': 'user'
        }

def detect_format(file_path: str) -> str:
    """Detect the format of a conversation file"""
    try:
        with open(file_path, 'r', encoding='utf-8') as file:
            first_line = file.readline().strip()
            
        # Try to parse as JSON
        try:
            json.loads(first_line)
            return 'json'
        except:
            pass
        
        # Check if it looks like Slack export
        if 'ts' in first_line and ('user' in first_line or 'bot_id' in first_line):
            return 'slack'
        
        # Default to text
        return 'text'
        
    except Exception:
        return 'text'

def get_converter(file_format: str) -> ConversationConverter:
    """Get the appropriate converter for the file format"""
    converters = {
        'json': JsonConversationConverter(),
        'slack': SlackConversationConverter(),
        'text': TextConversationConverter()
    }
    return converters.get(file_format, TextConversationConverter())

def main():
    """Main function for command-line usage"""
    parser = argparse.ArgumentParser(description='Convert conversation files to CSV format')
    
    parser.add_argument('input', help='Input conversation file path')
    parser.add_argument('output', help='Output CSV file path')
    parser.add_argument('--format', '-f', choices=['json', 'slack', 'text', 'auto'], 
                       default='auto', help='Input file format (default: auto-detect)')
    parser.add_argument('--verbose', '-v', action='store_true', help='Verbose output')
    
    args = parser.parse_args()
    
    # Set up logging
    level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(level=level, format='%(levelname)s: %(message)s')
    
    # Check if input file exists
    if not Path(args.input).exists():
        logger.error(f"Input file not found: {args.input}")
        return 1
    
    # Detect format if auto
    if args.format == 'auto':
        detected_format = detect_format(args.input)
        logger.info(f"Detected format: {detected_format}")
        args.format = detected_format
    
    # Get converter and convert
    converter = get_converter(args.format)
    success = converter.convert(args.input, args.output)
    
    return 0 if success else 1

if __name__ == "__main__":
    exit(main())
