
import json
from codegen.models.userstories import ProductBacklog, Epics


# Create a dummy ProductBacklog object
backlog = ProductBacklog(
    project_name="Test Project",
    project_summary="A test project",
    epics=[
        Epics(
            epic_id="1",
            epic_title="Epic 1",
            epic_description="Description 1",
            user_stories=[]
        )
    ]
)

print("Attempting json.dumps(backlog)...")
try:
    print(json.dumps(backlog, indent=2))
except TypeError as e:
    print(f"Caught expected error: {e}")

print("\nAttempting backlog.model_dump_json(indent=2)...")
try:
    # Try Pydantic v2 method
    print(backlog.model_dump_json(indent=2))
    print("Success with model_dump_json")
except AttributeError:
    print("model_dump_json not found, trying .json()")
    try:
        # Pydantic v1 method
        print(backlog.json(indent=2))
        print("Success with .json()")
    except Exception as e:
        print(f"Failed with .json(): {e}")
