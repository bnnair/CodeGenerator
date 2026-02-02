# Update your Mistral_provider.py to better handle CrewAI requirements
import traceback
from typing import Optional, Dict, Any, Union, List
from codegen.utils.logger import get_logger
from time import time, sleep
import os
import json
from openai import OpenAI
from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, BaseMessage

logger = get_logger(__name__)

class MistralModel:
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
        self.default_temperature = kwargs.get('temperature', 0.7)
        self.default_max_tokens = kwargs.get('max_tokens')
        
        logger.info(f"Initialized MistralModel: {self.llm_model}")

    def invoke(self, prompt: Union[str, List[BaseMessage]], **kwargs) -> AIMessage:
        """Invoke the model with the given prompt"""
        max_retries = kwargs.get('max_retries', self.max_retries)
        temperature = kwargs.get('temperature', self.default_temperature)
        max_tokens = kwargs.get('max_tokens', self.default_max_tokens)
        
        # Convert prompt to messages format
        messages = []
        if isinstance(prompt, str):
            messages = [{"role": "user", "content": prompt}]
        elif isinstance(prompt, list):
            for msg in prompt:
                if isinstance(msg, SystemMessage):
                    messages.append({"role": "system", "content": msg.content})
                elif isinstance(msg, HumanMessage):
                    messages.append({"role": "user", "content": msg.content})
                elif isinstance(msg, AIMessage):
                    messages.append({"role": "assistant", "content": msg.content})
                elif isinstance(msg, dict):
                    # Handle raw dicts if passed
                    messages.append(msg)
                else:
                    # Fallback for other message types
                    messages.append({"role": "user", "content": str(msg.content if hasattr(msg, 'content') else msg)})
        
        for attempt in range(max_retries):
            try:
                logger.info(f"Attempt {attempt + 1}/{max_retries} to invoke Mistral API")
                
                client = OpenAI(
                    api_key=self.api_key_string, 
                    base_url=self.base_url,
                    timeout=self.timeout
                )
                
                request_params = {
                    "model": self.llm_model,
                    "messages": messages,
                    "temperature": temperature
                }
                
                if max_tokens:
                    request_params["max_tokens"] = max_tokens
                
                if attempt > 0:
                    sleep_time = (attempt) * 2
                    logger.info(f"Waiting {sleep_time} seconds before retry...")
                    sleep(sleep_time)
                
                response = client.chat.completions.create(**request_params)
                
                if response.choices and response.choices[0].message:
                    content = response.choices[0].message.content.strip()
                    return AIMessage(content=content)
                else:
                    raise ValueError("Empty response from API")

            except Exception as e:
                logger.error(f"Error in Mistral API call (attempt {attempt + 1}): {str(e)}")
                logger.debug(f"Full traceback:\n{traceback.format_exc()}")
                
                if attempt == max_retries - 1:
                    # Return an error message wrapped in AIMessage to prevent agent crashes
                    # but indicate failure clearly in the content
                    return AIMessage(content=f"Error: Failed to get response from Mistral API. Details: {str(e)}")
    
    def health_check(self) -> bool:
        """Check if the model is healthy and accessible"""
        try:
            test_response = self.invoke("Hello", max_tokens=5)
            # Check if we got a valid AIMessage back
            return (test_response is not None and 
                   isinstance(test_response, AIMessage) and
                   not test_response.content.startswith("Error:"))
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            return False