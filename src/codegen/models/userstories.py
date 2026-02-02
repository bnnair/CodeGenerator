from pydantic import BaseModel, Field
from typing import List, Union, Dict, Any,Optional, TypedDict, Annotated, Literal
from enum import Enum
import operator
from datetime import datetime



class UserStory(BaseModel):
    """Model for a single user story in the backlog."""
    story_id: str = Field(..., description="Unique identifier for the story")
    title: str = Field(..., description="Short, descriptive title")
    story_description: str = Field(..., description="Detailed description as a user story")
    acceptance_criteria: List[str] = Field(..., description="List of acceptance criteria")
    story_points: int = Field(..., description="Estimated complexity (e.g., 1, 2, 3, 5, 8)")
    priority: str = Field(..., description="Priority: High, Medium, Low")


class UserStoryPruned(BaseModel):
    """Model for a single user story in the backlog."""
    story_id: str = Field(..., description="Unique identifier for the story")
    title: str = Field(..., description="Short, descriptive title")
    story_description: str = Field(..., description="Detailed description as a user story")


class Epics(BaseModel):
    """Model for a single epic in the backlog."""
    epic_id: str = Field(..., description="Unique identifier for the epic")
    epic_title: str = Field(..., description="Short, descriptive title")
    epic_description: str = Field(..., description="Detailed description of the epic")
    user_stories: List[UserStory] = Field(..., description="List of user stories")

class EpicsPruned(BaseModel):
    """Model for a single epic in the backlog."""
    epic_id: str = Field(..., description="Unique identifier for the epic")
    epic_title: str = Field(..., description="Short, descriptive title")
    epic_description: str = Field(..., description="Detailed description of the epic")
    user_stories: List[UserStoryPruned] = Field(..., description="List of user stories")

class ProductBacklog(BaseModel):
    """Model for the complete product backlog."""
    project_name: str = Field(..., description="Name of the project")
    project_summary: str = Field(..., description="Brief summary of the project")
    epics: List[Epics] = Field(..., description="List of epics")

class ProductBacklogPruned(BaseModel):
    """Model for the complete product backlog."""
    project_name: str = Field(..., description="Name of the project")
    project_summary: str = Field(..., description="Brief summary of the project")
    epics: List[EpicsPruned] = Field(..., description="List of epics")

class Review(BaseModel):
    """Model for a review of the product backlog."""
    review_id: int = Field(..., description="ID of the review")
    review_type: Literal["design", "development", "testing", "defect_fixing", "completed"] = Field(default="design", description="Type of review")
    review_content: str = Field(..., description="Detailed review content")
    action_required: str = Field(..., description="Action required to address the feedback")

class BacklogReview(BaseModel):
    """Review of the product backlog"""
    project_id: int = Field(..., description="ID of the project")
    backlog_id: int = Field(..., description="ID of the backlog")
    review_list: List[Review] = Field(..., description="List of reviews")
    created_by: str = Field(default="backlog_reviewer_agent", description="Agent that created this review")
    created_at: str = Field(default=datetime.now().isoformat(), description="Timestamp of the review")
    
class HighLevelDesign(BaseModel):
    """Model for high-level design"""
    id: int = Field(..., description="ID of the high-level design")
    backlog_id: int = Field(..., description="ID of the backlog")
    high_level_design: str = Field(..., description="High-level design")
    version: int = Field(default=1, description="Version of the HLD")
    status: Literal["draft", "under_review", "approved", "needs_revision"] = Field(default="draft")
    created_by: str = Field(default="application_architect")
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    reviewed_by: Optional[str] = Field(default=None, description="Agent that reviewed this HLD")
    reviewed_at: Optional[str] = Field(default=None, description="Timestamp of the review")

class LowLevelDesign(BaseModel):
    """Model for low-level design"""
    id: int = Field(..., description="ID of the low-level design")
    backlog_id: int = Field(..., description="ID of the backlog")
    high_level_design_id: int = Field(..., description="ID of the high-level design")
    epic_id: str = Field(..., description="ID of the epic")
    low_level_design: str = Field(..., description="Low-level design")
    version: int = Field(default=1, description="Version of the LLD")
    status: Literal["draft", "under_review", "approved", "needs_revision"] = Field(default="draft")
    created_by: str = Field(default="application_architect")
    created_at: str = Field(default_factory=lambda: datetime.now().isoformat())
    reviewed_by: Optional[str] = Field(default=None, description="Agent that reviewed this LLD")
    reviewed_at: Optional[str] = Field(default=None, description="Timestamp of the review")

class DesignResponse(BaseModel):
    """Complete design response from architect"""
    high_level_design: HighLevelDesign
    low_level_designs: List[LowLevelDesign]  # Multiple LLDs for different components
    architecture_decisions: List[str]
    technical_constraints: Dict[str, str]
    next_steps: List[str]

class DesignStage(str, Enum):
    """Design stages in the workflow"""
    BACKLOG = "backlog"
    HLD_CREATION = "hld_creation"
    HLD_REVIEW = "hld_review"
    HLD_REVISION = "hld_revision"
    HLD_APPROVED = "hld_approved"
    LLD_CREATION = "lld_creation"
    LLD_REVIEW = "lld_review"
    LLD_REVISION = "lld_revision"
    LLD_APPROVED = "lld_approved"
    COMPLETED = "completed"

class DevelopmentStage(str, Enum):
    """Track development progress stages"""
    BACKLOG = "backlog"
    HIGH_LEVEL_DESIGN = "high_level_design"
    LOW_LEVEL_DESIGN = "low_level_design"
    DEVELOPMENT = "development"
    TESTING = "testing"
    DEFECT_FIXING = "defect_fixing"
    COMPLETED = "completed"


class AgentRole(str, Enum):
    """Agent roles in the system"""
    PROJECT_MANAGER = "project_manager"
    APPLICATION_ARCHITECT = "application_architect"
    SENIOR_ARCHITECT_REVIEWER = "senior_architect_reviewer"
    TEAM_LEADER = "team_leader"
    SENIOR_DEVELOPER = "senior_developer"


class StoryAssigned(BaseModel):
    """Story assigned to a developer"""
    id: int = Field(..., description="ID of the story")
    epic_id: str = Field(..., description="ID of the epic")
    story_id: str = Field(..., description="ID of the story")
    user_story: UserStory = Field(..., description="User story")
    assigned_developer: Optional[str] = Field(..., description="Developer assigned to the story")
    status: DevelopmentStage = Field(..., description="Status of the story")
    code: Optional[str] = Field(..., description="Code for the story")
    created_at: str = Field(default=datetime.now().isoformat(), description="Timestamp of the story")


class EpicStoryAssignedList(BaseModel):
    """List of stories assigned to a developer"""
    epic_id: str = Field(..., description="ID of the epic")
    story_assigned_list: List[StoryAssigned] = Field(..., description="List of stories assigned to a developer")

# class TestCase(BaseModel):
#     """Test cases for a story"""
#     id: int = Field(..., description="ID of the test case")
#     test_case: str = Field(..., description="Test case")
#     test_result: str = Field(..., description="Test result")
#     created_at: str = Field(default=datetime.now().isoformat(), description="Timestamp of the test case")


# class StoryTestSuite(BaseModel):
#     """Test suite for a story"""
#     id: int = Field(..., description="ID of the test suite")
#     story_id: str = Field(..., description="ID of the story")
#     test_cases: List[TestCase] = Field(..., description="List of test cases")
#     created_at: str = Field(default=datetime.now().isoformat(), description="Timestamp of the test suite")


# class EpicTestSuiteList(BaseModel):
#     """List of test suites for a story"""
#     epic_id: str = Field(..., description="ID of the epic")
#     test_suites: List[StoryTestSuite] = Field(..., description="List of test suites for a story")

# class BacklogTestSuite(BaseModel):
#     """Test suite for a story"""
#     id: int = Field(..., description="ID of the test suite")
#     epic_test_cases: List[EpicTestSuiteList] = Field(..., description="List of test cases")
#     created_at: str = Field(default=datetime.now().isoformat(), description="Timestamp of the test suite")

# class DefectSeverity(str, Enum):
#     """Defect severity levels"""
#     CRITICAL = "critical"
#     HIGH = "high"
#     MEDIUM = "medium"
#     LOW = "low"


# class Defect(BaseModel):
#     """Defect tracking"""
#     id: int = Field(..., description="ID of the defect")
#     description: str = Field(..., description="Description of the defect")
#     severity: DefectSeverity = Field(..., description="Severity of the defect")
#     epic_id: str = Field(..., description="ID of the epic")
#     developer_assigned: Optional[str]
#     status: str  # "open", "in_progress", "fixed", "verified"
#     fix_code: Optional[str]
#     test_result: Optional[Dict]

class State(TypedDict):
    """Main state container for the workflow"""
    # Project-level data
    product_backlog: ProductBacklog
    backlog_id: int
    pruned_backlog: ProductBacklogPruned
    current_epic: Epics
    max_epic_count: int
    current_epic_index: int

    project_id: int

    high_level_designs: List[HighLevelDesign] = []
    low_level_designs: List[LowLevelDesign] = []
    
    # Current focus
    current_hld_id: Optional[int] = None
    current_lld_id: Optional[int] = None
    current_stage: DesignStage = DesignStage.BACKLOG

    # Review tracking
    current_feedback: BacklogReview
    last_feedback: BacklogReview
    
    # Iteration tracking
    hld_iteration: int
    lld_iteration: int
    max_hld_lld_iteration : int

    # Status flags
    hld_approved: bool
    lld_approved: bool
    needs_pm_intervention: bool

    # Development tracking
    # epics_list: List[Epics]
    # stories_list: List[UserStory]
    
    # Agent assignments
    application_architect_assigned: bool
    senior_architect_assigned: bool
    team_leader_assigned: bool
    # developers_assigned: List[str]
    # testers_assigned: List[str]
    
    # Code management
    # merged_code: Optional[str]
    # individual_codes: Dict[str, str]  # developer_id -> code
    
    # Testing
    # test_results: List[Dict]
    # defects: List[Defect]
    # current_defect_index: int
    
    # Agent communication
    messages: Annotated[List[str], operator.add]
    design_decisions: Annotated[List[str], operator.add]
    errors: Annotated[List[str], operator.add]
    
    # Status tracking
    is_complete: bool
    # iteration_count: int
    # Control flow
    should_continue: bool


