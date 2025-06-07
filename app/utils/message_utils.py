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
            formatted_messages.append({
                "role": msg.get("role", "user"),
                "content": msg.get("content", ""),
                "name": msg.get("name", "Unknown")
            })
            
    return formatted_messages 