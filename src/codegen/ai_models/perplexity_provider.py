# Update your Perplexity_provider.py to better handle CrewAI requirements
import traceback
from typing import Optional, Dict, Any, Union
from codegen.utils.logger import get_logger
from time import time, sleep
import os
import json
from openai import OpenAI

logger = get_logger(__name__)

class PerplexityModel:
    def __init__(
        self, 
        api_key_string: str, 
        model_name: str, 
        base_url: Optional[str] = None,
        **kwargs
    ):       
        # self.api_key = os.getenv(api_key_string)
        if not api_key_string:
            raise ValueError(f"API key environment variable '{api_key_string}' not found")
            
        self.llm_model = model_name
        self.api_key_string = api_key_string
        self.base_url = base_url
        self.timeout = kwargs.get('timeout', 30)
        self.max_retries = kwargs.get('max_retries', 3)
        self.default_temperature = kwargs.get('temperature', 0.8)
        self.default_max_tokens = kwargs.get('max_tokens')
        
        logger.info(f"Initialized PerplexityModel: {self.llm_model}")

    def invoke(self, prompt: str, **kwargs) -> Union[str, Dict]:
        """Invoke the model with the given prompt"""
        max_retries = kwargs.get('max_retries', self.max_retries)
        temperature = kwargs.get('temperature', self.default_temperature)
        max_tokens = kwargs.get('max_tokens', self.default_max_tokens)
        
        for attempt in range(max_retries):
            try:
                logger.info(f"Attempt {attempt + 1}/{max_retries} to invoke Perplexity API")
                
                client = OpenAI(
                    api_key=self.api_key_string, 
                    base_url=self.base_url,
                    timeout=self.timeout
                )
                
                # For CrewAI compatibility, we can handle both single prompts and message lists
                if isinstance(prompt, list):
                    # If prompt is already a list of messages (for future compatibility)
                    messages = prompt
                else:
                    # Convert single prompt to messages format
                    messages = [{"role": "user", "content": prompt}]
                
                request_params = {
                    "model": self.llm_model,
                    "messages": messages,
                    "temperature": temperature
                }
                
                if max_tokens:
                    request_params["max_tokens"] = max_tokens
                
                # Add delay between retries
                if attempt > 0:
                    sleep_time = (attempt) * 10
                    logger.info(f"Waiting {sleep_time} seconds before retry...")
                    sleep(sleep_time)
                
                response = client.chat.completions.create(**request_params)
                
                if response.choices and response.choices[0].message:
                    return response.choices[0].message.content.strip()
                else:
                    raise ValueError("Empty response from API")

            except json.JSONDecodeError as e:
                logger.error(f"JSON decode error (attempt {attempt + 1}): {e}")
                if attempt == max_retries - 1:
                    return {"error_status_900": f"JSON decode error - {str(e)}"}
                    
            except Exception as e:
                logger.error(f"Error in Perplexity API call (attempt {attempt + 1}): {str(e)}")
                logger.debug(f"Full traceback:\n{traceback.format_exc()}")
                
                if attempt == max_retries - 1:
                    return {"error_status_900": f"API call error - {str(e)}"}
    
    def health_check(self) -> bool:
        """Check if the model is healthy and accessible"""
        try:
            test_response = self.invoke("Hello", max_tokens=5)
            return (test_response is not None and 
                   not isinstance(test_response, dict) or 
                   'error_status_' not in str(test_response))
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False