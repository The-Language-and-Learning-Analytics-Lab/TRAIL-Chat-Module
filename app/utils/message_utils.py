from typing import Dict, List

def format_context_for_api(context: Dict) -> List[Dict]:
    """Convert memory manager context into API message format
    
    Args:
        context (Dict): Context from memory manager containing messages and latest_memory
        
    Returns:
        List[Dict]: Messages formatted for API calls with proper role and name fields
    """
    formatted_messages = []
    
    # Add messages from context
    if "messages" in context:
        for msg in context["messages"]:
            # Sanitize name to match OpenAI pattern: no spaces, special chars, or slashes
            user_name = msg.get("name", "Unknown")
            sanitized_name = ''.join(c for c in user_name if c.isalnum() or c in '_-').strip()
            if not sanitized_name:  # Fallback if name becomes empty after sanitization
                sanitized_name = 'User'
                
            formatted_messages.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", ""),
                "name": sanitized_name
            })
            
    return formatted_messages 