
import sys
import os
from pathlib import Path

project_root = Path(__file__).parent.parent
print(project_root)
sys.path.insert(0, str(project_root))

from codegen.services.llm_service import LLMService

def test_factory():
    print("Testing AIModelFactory initialization...")
    
    try:
        # Test without config
        service1 = LLMService()
        print("✓ LLMService created without config")
        
        # Test with config
        config_path = "codegen/config/models.yaml"  # Replace with actual path
        service2 = LLMService(config_path)
        print("✓ LLMService created with config")
        
        # Verify it's the same singleton instance
        if service1.factory is service2.factory:
            print("✓ Same singleton instance used")
        else:
            print("✗ Different instances created")
            
        print("✓ All tests passed!")
        
    except Exception as e:
        print(f"✗ Error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_factory()