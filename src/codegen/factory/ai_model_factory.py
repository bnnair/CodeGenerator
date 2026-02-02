# ai_model_factory.py
import os
import yaml
import json
import importlib
from typing import Dict, Any, List, Optional
from pathlib import Path
from codegen.utils.logger import get_logger

logger = get_logger(__name__)

class AIModelFactory:
    _instance = None
    _model_configs = None
    _provider_configs = None
    _initialized = False
    
    def __new__(cls):
        logger.info("Creating new instance of AIModelFactory")
        if cls._instance is None:
            cls._instance = super(AIModelFactory, cls).__new__(cls)
        return cls._instance
    
    def __init__(self, config_path: Optional[str] = None):
        logger.info("Initializing AIModelFactory")
        if not self._initialized:
            self.config_path = config_path or os.path.join(
                Path(__file__).resolve().parent.parent, "config", "models.yaml"
            )
            self._load_configurations()
            self._initialized = True
    
    def _load_configurations(self):
        """Load model and provider configurations from file"""
        logger.info("Loading configurations")
        config_file = Path(self.config_path)
        
        if not config_file.exists():
            raise FileNotFoundError(f"Configuration file not found: {self.config_path}")
        
        with open(config_file, 'r', encoding='utf-8') as f:
            if self.config_path.endswith('.yaml') or self.config_path.endswith('.yml'):
                config_data = yaml.safe_load(f)
            else:
                config_data = json.load(f)
        
        self._model_configs = config_data.get('models', {})
        self._provider_configs = config_data.get('providers', [])
        
        logger.info(f"Loaded configurations for {len(self._model_configs)} model types")
    
    def create_model(self, model_type: str, provider_name: Optional[str] = None, **kwargs) -> Any:
        """Create model instance with dynamic configuration"""
        logger.info("Creating model instance in AIModelFactory")
        # Find matching provider configuration
        provider_config = self._find_provider_config(model_type, provider_name)
        if not provider_config:
            raise ValueError(f"No provider configuration found for: {model_type}")
        
        # Get model specification
        model_spec = self._model_configs.get(model_type)
        if not model_spec:
            raise ValueError(f"Model type not supported: {model_type}")
        
        # Prepare constructor arguments
        constructor_args = self._prepare_arguments(model_spec, provider_config, kwargs)
        
        # Dynamically create instance
        return self._instantiate_model(model_spec['class_path'], constructor_args)
    
    def _find_provider_config(self, model_type: str, provider_name: Optional[str] = None) -> Dict[str, Any]:
        """Find provider configuration for the specified model type"""
        logger.info("Finding provider configuration for model type: {}".format(model_type))
        for config in self._provider_configs:
            if provider_name:
                # Specific provider requested
                if (config.get("name") == model_type and 
                    config.get("provider_name") == provider_name):
                    return config
            else:
                # Use first matching provider
                if config.get("name") == model_type:
                    return config
        return None
    
    def _prepare_arguments(self, model_spec: Dict, provider_config: Dict, extra_kwargs: Dict) -> Dict[str, Any]:
        """Prepare constructor arguments by merging defaults, required, and optional params"""
        logger.info("Preparing constructor arguments for model type")
        constructor_args = {}
        
        # Add default parameters
        default_params = model_spec.get('default_params', {})
        if default_params is not None:
            constructor_args.update(default_params)
        
        # Add required parameters (override defaults if present)
        required_params = model_spec.get('required_params', [])
        for param in required_params:
            if param in provider_config:
                value = self._resolve_env_vars(provider_config[param])
                constructor_args[param] = value
            elif param in extra_kwargs:
                constructor_args[param] = extra_kwargs[param]
            else:
                raise ValueError(f"Required parameter '{param}' missing from provider config")
        
        # Add optional parameters
        optional_params = model_spec.get('optional_params', [])
        for param in optional_params:
            if param in provider_config and param not in constructor_args:
                value = self._resolve_env_vars(provider_config[param])
                constructor_args[param] = value
            elif param in extra_kwargs and param not in constructor_args:
                constructor_args[param] = extra_kwargs[param]
        
        # Add any extra kwargs that match model parameters
        for key, value in extra_kwargs.items():
            if key not in constructor_args:
                constructor_args[key] = value
        
        return constructor_args
    
    def _resolve_env_vars(self, value: Any) -> Any:
        """Resolve environment variables in configuration values"""
        logger.info("Resolving environment variables in configuration values")
        if isinstance(value, str) and value .startswith('${') and value.endswith('}'): 
            env_var = value[2:-1]
            return os.getenv(env_var, value)
        return value
    
    def _instantiate_model(self, class_path: str, constructor_args: Dict) -> Any:
        """Dynamically import and instantiate the model class"""
        logger.info("Instantiating model class in AIModelFactory")
        try:
            module_path, class_name = class_path.rsplit('.', 1)
            module = importlib.import_module(module_path)
            model_class = getattr(module, class_name)
            
            logger.info(f"Instantiating {class_name} with args: {list(constructor_args.keys())}")
            return model_class(**constructor_args)
            
        except (ImportError, AttributeError, ValueError) as e:
            logger.error(f"Failed to instantiate model {class_path}: {e}")
            raise
    
    def get_available_models(self) -> List[str]:
        """Get list of available model types"""
        logger.info("Getting list of available model types")
        return list(self._model_configs.keys())
    
    def get_model_config(self, model_type: str) -> Dict[str, Any]:
        """Get configuration for a specific model type"""
        logger.info("Getting configuration for model type: {}".format(model_type))
        return self._model_configs.get(model_type, {})
    
    def get_providers_for_model(self, model_type: str) -> List[Dict]:
        """Get all available providers for a model type"""
        logger.info("Getting all available providers for model type: {}".format(model_type))
        return [config for config in self._provider_configs if config.get("name") == model_type]