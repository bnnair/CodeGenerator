# llm_service.py
from typing import Dict, Any, Optional
from codegen.factory.ai_model_factory import AIModelFactory
from codegen.utils.logger import get_logger

logger = get_logger(__name__)

class LLMService:
    _instance = None
    _initialized = False

    def __new__(cls, *args, **kwargs):
        if cls._instance is None:
            cls._instance = super(LLMService, cls).__new__(cls)
        return cls._instance

    def __init__(self, config_path: Optional[str] = None):
        if not self._initialized:
            logger.info("Initializing LLMService")
            self.factory = AIModelFactory()  # Create singleton
            self._model_cache = {}
            self._initialized = True

        
    def get_model(self, model_type: str, provider_name: Optional[str] = None, **kwargs) -> Any:
        """Get a model instance, using cache if available"""
        logger.info(f"Getting model instance: {model_type}")
        cache_key = f"{model_type}:{provider_name}" if provider_name else model_type
        
        if cache_key not in self._model_cache:
            logger.info(f"Creating new model instance: {cache_key}")
            model = self.factory.create_model(model_type, provider_name, **kwargs)
            self._model_cache[cache_key] = model
        else:
            logger.debug(f"Using cached model instance: {cache_key}")
        logger.info(f"Returning model instance: cache_key: {cache_key}")
        return self._model_cache[cache_key]
    
    def invoke_model(self, model_type: str, prompt: str, 
                    provider_name: Optional[str] = None, **kwargs) -> str:
        """Convenience method to get model and invoke in one call"""
        model = self.get_model(model_type, provider_name, **kwargs)
        logger.info(f"Invoking model: {model_type}")
        return model.invoke(prompt, **kwargs)
    
    def get_available_models(self) -> Dict[str, Any]:
        """Get information about available models"""
        logger.info("Getting available models")
        models = self.factory.get_available_models()
        logger.info(f"Available models: {models}")
        model_info = {}
        
        for model_type in models:
            model_info[model_type] = {
                'config': self.factory.get_model_config(model_type),
                'providers': self.factory.get_providers_for_model(model_type)
            }
        
        return model_info
    
    def health_check(self, model_type: str, provider_name: Optional[str] = None) -> bool:
        """Check if a specific model is healthy"""
        try:
            model = self.get_model(model_type, provider_name)
            if hasattr(model, 'health_check'):
                return model.health_check()
            else:
                # Basic health check - try to create the model
                test_response = model.invoke("test", max_tokens=5)
                return test_response is not None
        except Exception as e:
            logger.error(f"Health check failed for {model_type}: {e}")
            return False
    
    def clear_cache(self):
        """Clear the model cache"""
        self._model_cache.clear()
        logger.info("Model cache cleared")