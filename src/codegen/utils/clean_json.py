import re
import json
from codegen.utils.logger import get_logger

logger = get_logger(__name__)


def clean_output(text: str) -> str:
    """Remove markdown code fences from output"""
    # Remove ```markdown, ```json, or ``` markers
    text = re.sub(r'^```(?:markdown|json)?\s*\n', '', text, flags=re.MULTILINE)
    text = re.sub(r'\n```\s*$', '', text, flags=re.MULTILINE)
    cleaned = text.strip()
    return cleaned


def clean_markdown_json(json_string):
    """
    Remove Markdown code block markers from JSON string
    Handles various formats:
    - ```json { ... } ```
    - ``` { ... } ```
    - ~~~json { ... } ~~~
    - And other variants
    """
    if not isinstance(json_string, str):
        return json_string
    
    # Remove ```json and ``` markers (with optional language specification)
    # Handles: ```json, ```JSON, ```, ~~~json, ~~~
    cleaned = re.sub(r'^```\w*\s*', '', json_string, flags=re.MULTILINE | re.IGNORECASE)
    cleaned = re.sub(r'^~~~\w*\s*', '', cleaned, flags=re.MULTILINE | re.IGNORECASE)
    cleaned = re.sub(r'\s*```\s*$', '', cleaned, flags=re.MULTILINE | re.IGNORECASE)
    cleaned = re.sub(r'\s*~~~\s*$', '', cleaned, flags=re.MULTILINE | re.IGNORECASE)
    
    # Also handle cases where markers might be on the same line as JSON
    cleaned = re.sub(r'^```\w*\s*\{', '{', cleaned, flags=re.MULTILINE | re.IGNORECASE)
    cleaned = re.sub(r'^~~~\w*\s*\{', '{', cleaned, flags=re.MULTILINE | re.IGNORECASE)
    cleaned = re.sub(r'\}\s*```\s*$', '}', cleaned, flags=re.MULTILINE | re.IGNORECASE)
    cleaned = re.sub(r'\}\s*~~~\s*$', '}', cleaned, flags=re.MULTILINE | re.IGNORECASE)
    
    return cleaned.strip()

def progressive_json_repair(json_string):

    # Strategy 0: Clean Markdown first
    def clean_markdown(s):
        return clean_markdown_json(s)

    """Try multiple repair strategies with increasing aggressiveness"""
    strategies = [
        clean_markdown,
        
        # Strategy 1: Basic comma fixes
        lambda s: re.sub(r'"\s*\n\s*"', '",\n"', s),
        
        # Strategy 2: Same-line comma fixes  
        lambda s: re.sub(r'"\s*"\s*"', '","', s),
        
        # Strategy 3: Remove trailing commas
        lambda s: re.sub(r',\s*\]', ']', re.sub(r',\s*\}', '}', s)),
        
        # Strategy 4: Add missing commas before objects/arrays
        lambda s: re.sub(r'"\s*\{', '", {', re.sub(r'"\s*\[', '", [', s)),
    ]
    
    current_string = json_string
    
    for i, strategy in enumerate(strategies):
        try:
            current_string = strategy(current_string)
            parsed = json.loads(current_string)
            logger.info(f"✅ Repaired with strategy {i + 1}")
            return parsed
        except json.JSONDecodeError as e:
            logger.error(f"❌ Strategy {i + 1} failed: {e}")
            continue


# More robust version that looks for JSON structure
def extract_json_safely(text):
    """
    More robust JSON extraction that handles various formats and markdown.
    """
    # First, try to find JSON within markdown code blocks
    code_block_pattern = r'```(?:json)?\s*([\s\S]*?)\s*```'
    code_matches = re.findall(code_block_pattern, text)
    
    for match in code_matches:
        try:
            cleaned = match.strip()
            parsed = json.loads(cleaned)
            return cleaned, parsed
        except:
            continue
    
    # If no code block, look for JSON objects directly
    # Find the first { and then try to parse from there
    start_idx = text.find('{')
    if start_idx == -1:
        return None, None
    
    # Try to parse from different potential end points
    text_to_check = text[start_idx:]
    
    # Try to find the matching closing brace
    stack = []
    end_idx = -1
    
    for i, char in enumerate(text_to_check):
        if char == '{':
            stack.append(char)
        elif char == '}':
            if stack:
                stack.pop()
                if not stack:  # Found matching closing brace
                    end_idx = i + 1
                    break
    
    if end_idx != -1:
        json_str = text_to_check[:end_idx]
        try:
            cleaned = json_str.strip()
            parsed = json.loads(cleaned)
            return cleaned, parsed
        except:
            pass
    
    return None, None
