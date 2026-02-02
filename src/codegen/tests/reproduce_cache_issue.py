import sys
from pathlib import Path

# Add project root to python path
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from codegen.services.llm_service import LLMService

def reproduce_issue():
    print("reproducing cache issue...")
    
    # Instantiate service 1
    service1 = LLMService()
    print(f"Service 1 ID: {id(service1)}")
    
    # Instantiate service 2
    service2 = LLMService()
    print(f"Service 2 ID: {id(service2)}")
    
    # Check if they are the same instance
    if service1 is service2:
        print("PASS: Services are the same instance (Singleton working)")
        return True
    else:
        print("FAIL: Services are different instances (Cache will not be shared)")
        return False

if __name__ == "__main__":
    success = reproduce_issue()
    if not success:
        sys.exit(1)
