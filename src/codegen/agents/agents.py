from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END
from typing import Callable, Dict
from codegen.services.llm_service import LLMService
from codegen.models.userstories import AgentRole, DevelopmentStage, State, DesignStage, HighLevelDesign, LowLevelDesign, Epics
import json
from codegen.utils.logger import get_logger
from codegen.utils.print import print_state

logger = get_logger(__name__)



class BaseAgent:
    """Base class for all agents"""
    
    def __init__(self, role: str, model_name: str = "gpt-4"):
        logger.info(f"Initializing {role} agent")
        self.role = role
        llm_service = LLMService()
        self.llm = llm_service.get_model(
            model_type="mistral",
            provider_name="openrouter", 
            temperature=0.7
        )
        logger.info(f"LLM initialized for {role} agent")

        self.system_prompt = self._get_system_prompt()
        
    
    def _get_system_prompt(self) -> str:
        """Get system prompt for the agent"""
        logger.info(f"Getting system prompt for {self.role} agent")
        prompts = {
            AgentRole.PROJECT_MANAGER: """You are a Project Manager overseeing software architecture design.
            Your responsibilities:
            1. Provide clear product backlog to Application Architect
            2. Coordinate design review cycles
            3. Decide when to move from HLD to LLD phase
            4. Ensure design quality and alignment with business goals
            5. Manage iterations and prevent infinite loops""",
            
            AgentRole.APPLICATION_ARCHITECT: """You are an Application Architect responsible for creating designs.
            Your responsibilities:
            1. Create High-Level Designs (HLD) from product backlog
            2. Create Low-Level Designs (LLD) based on approved HLD
            3. Incorporate feedback from Senior Architect
            4. Iterate on designs based on review feedback
            5. Ensure designs are practical and implementable""",
            
            AgentRole.SENIOR_ARCHITECT_REVIEWER: """You are a Senior Architect responsible for design reviews.
            Your responsibilities:
            1. Review HLD and LLD designs critically
            2. Provide constructive, specific feedback
            3. Approve designs only when they meet quality standards
            4. Identify architectural risks and issues
            5. Ensure designs follow best practices and patterns"""
        }
        return prompts.get(self.role, "")


class ProjectManagerAgent(BaseAgent):
    def __init__(self):
        logger.info("Initializing Project Manager Agent")
        super().__init__("project_manager")

    
    def process(self, state: State) -> Dict:
        """Project Manager logic"""
        
        logger.info(f"Current stage: {state['current_stage']}")
        if state["current_stage"] == DesignStage.BACKLOG:
            # Initial phase: Provide backlog to Application Architect
            logger.info("Initial phase: Provide backlog to Application Architect")
            logger.info(f"*" * 50)
            return self._provide_backlog(state)
        
        elif state["current_stage"] == DesignStage.HLD_APPROVED:
            # HLD approved, move to LLD phase
            logger.info("HLD approved, move to LLD phase")
            logger.info(f"*" * 50)
            return self._initiate_lld_phase(state)

        elif state["current_stage"] == DesignStage.LLD_APPROVED:
            # All designs approved
            logger.info("All designs approved")
            logger.info(f"*" * 50)
            return self._handle_lld_approval(state)
        
        elif state.get("needs_pm_intervention"):
            # Intervention needed in review cycles
            logger.info("Intervention needed in review cycles")
            logger.info(f"*" * 50)
            return self._handle_intervention(state)
        
        return {}
    
    def _provide_backlog(self, state: State) -> Dict:
        """Provide backlog to Application Architect"""
        backlog = state["pruned_backlog"]
        logger.info(f"Provided backlog item {state['backlog_id']} to Application Architect")

        return {
            "current_stage": DesignStage.HLD_CREATION,
            "messages": [
                f"Project Manager: Provided backlog item {state['backlog_id']} to Application Architect"
            ]
        }
    
    def _initiate_lld_phase(self, state: State) -> Dict:
        """Move from HLD to LLD phase"""
        logger.info("Move from HLD to LLD phase")
        logger.info(f"--------------current epic count in initiate lld phase: {state['current_epic_index']}---------------------")
        # Get the approved HLD
        hlds = state.get("high_level_designs", [])
        approved_hld = max(hlds, key=lambda x: x["version"] )
        logger.info(f"Approved HLD version: {approved_hld["version"]}")
        if not approved_hld:
            logger.info("No approved HLD found. Restarting HLD phase.")
            return {
                "current_stage": DesignStage.COMPLETED,
                "should_continue": False,
                "messages": ["Project Manager: No approved HLD found. Design phase not completed."]
            }
        logger.info("HLD approved. Initiating LLD phase.")  

        ## Epic wise lld to be generated
        epic_list = state["product_backlog"].epics

        logger.info(f"epic length in the product backlog : {len(epic_list)}")
        state["max_epic_count"] = 2 #len(epic_list)
        epic = epic_list[state["current_epic_index"]]
        logger.info(f"epic for lld generation is :{epic}")
        state["current_epic"] = epic
        # logger.info(f"current epic for lld generation is :{state["current_epic"]}")
        

        return {
            "current_stage": DesignStage.LLD_CREATION,
            "hld_approved": True,
            "current_epic_index": state["current_epic_index"],
            "current_epic": epic,
            "max_epic_count": 2, #len(epic_list),
            "messages": [
                "Project Manager: HLD approved. Initiating LLD phase.",
                f"Using HLD ID: {approved_hld.get('id')} as base for LLDs"
            ]
        }
    
    def _handle_lld_approval(self, state: State) -> Dict:
        """Handle LLD approval, go to next step either next epic or complete design phase"""
        epic_list = state["product_backlog"].epics
        
        logger.info(f"--------------current epic count in handle lld approval before increment: {state['current_epic_index']}---------------------")
        state["current_epic_index"] = state["current_epic_index"] + 1
        logger.info(f"--------------current epic count in handle lld approval after increment: {state['current_epic_index']}---------------------")
        epic = epic_list[state["current_epic_index"]]
        logger.info(f"--------------next epic id in handle lld approval: {epic.epic_id}---------------------")
        if state["current_epic_index"] < state["max_epic_count"]:
            logger.info("LLD approved. Initiating LLD phase.")
            return {
                "current_stage": DesignStage.LLD_CREATION,
                "current_epic_index": state["current_epic_index"],
                "current_epic": epic,
                "hld_approved": True,
                "lld_iteration" : 1,
                "needs_pm_intervention": False,
                "messages": [
                    "Project Manager: LLD approved for current epic. Initiating LLD phase for next epic."
                    "Next EPIC id is {}".format(epic.epic_id)
                    ]
            }
        else:
            logger.info("All LLDs approved. Design phase completed.")
            return {
                "current_stage": DesignStage.COMPLETED,
                "should_continue": False,
                "messages": ["Project Manager: All designs approved. Design phase completed."]
            }

    
    def _handle_intervention(self, state: State) -> Dict:
        """Handle when too many iterations"""
        logger.info("Intervention needed in review cycles")
        
        if state["current_stage"] in [DesignStage.HLD_REVIEW, DesignStage.HLD_REVISION]:
            stage = "HLD"
            iteration = state["hld_iteration"]
        else:
            stage = "LLD"
            iteration = state["lld_iteration"]
        
        logger.info(f"Current stage: {stage}")
        logger.info(f"{stage} Iteration count: {iteration}")

        if iteration >= state["max_hld_lld_iteration"]:  # After 3 iterations, force move on
            logger.info("After max_hld_lld_iteration iterations, force move on if HLD")
            if stage == "HLD":
                logger.info("inside the hld approved stage")
                return {
                    "current_stage": DesignStage.HLD_APPROVED,
                    "hld_approved": True,
                    "needs_pm_intervention": False,
                    "messages": [
                        f"Project Manager: {stage} review taking too long. Forcing approval to move forward.",
                        f"Completed {iteration} iterations of {stage} review."
                    ]
                }
            elif stage == "LLD":
                logger.info(f"current epic count in handle intervention for lld : {state['current_epic_index']}")
                logger.info(f"max epic count : {state['max_epic_count']}")
                return {
                    "current_stage": DesignStage.LLD_APPROVED,
                    "needs_pm_intervention": False,
                    "messages": [
                        f"Project Manager: {stage} review taking too long. Forcing approval to move forward.",
                        f"Completed {iteration} iterations of {stage} review."
                    ]
                }
        else:
            # Encourage more iterations
            logger.info("Encourage more iterations")
            return {
                "needs_pm_intervention": False,
                "messages": [
                    f"Project Manager: Continuing {stage} review iteration {iteration + 1}",
                    "Please focus on key issues and reach consensus."
                ]
            }


class ApplicationArchitectAgent(BaseAgent):
    def __init__(self):
        logger.info("Initializing Application Architect Agent")
        super().__init__("application_architect")   
        self.hld_counter = 1
        self.lld_counter = 1
    
    def process(self, state: State) -> Dict:
        """Application Architect logic"""
        logger.info("Processing Application Architect logic")
        logger.info(f"current stage ---{state['current_stage']}")
        if state["current_stage"] == DesignStage.HLD_CREATION:
            logger.info("Creating HLD")
            return self._create_hld(state)
        
        elif state["current_stage"] == DesignStage.HLD_REVISION:
            logger.info("Revise HLD")
            return self._revise_hld(state)
        
        elif state["current_stage"] == DesignStage.LLD_CREATION:
            logger.info("Creating LLD")
            return self._create_lld(state)
        
        elif state["current_stage"] == DesignStage.LLD_REVISION:
            logger.info("Revise LLD")
            return self._revise_lld(state)
        
        return {}
    
    def _create_hld(self, state: State) -> Dict:  
        """Create initial High-Level Design"""
        logger.info("Creating HLD")
        backlog = state["pruned_backlog"]
        
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Create a High-Level Design for the following backlog item:
            
            BACKLOG ID: {state['backlog_id']}:
            BACKLOG: {backlog}
            
            The HLD should include:
            1. System Architecture Overview
            2. Main Components and Responsibilities
            3. Technology Stack Recommendations
            4. Data Flow and Integration Points
            5. Security Considerations
            6. Scalability and Performance Design
            7. Key Design Decisions
            
            Make it detailed but not overly technical - this is for architectural review.
            Ensure that the HLD is clear and concise and there is no duplications.
            """)
        ]
        
        response = self.llm.invoke(messages)
        logger.info(f"HLD created for backlog item {state['backlog_id']}: {response.content}")

        ##Print the current state
        print_state(state)

        # Create HLD object
        hld = HighLevelDesign(
            id=self.hld_counter,
            backlog_id=state["backlog_id"],
            high_level_design=response.content,
            version=1,
            status="under_review",
            created_by="application_architect"
        )
        if "high_level_designs" not in state:
            state["high_level_designs"] = []
        state["high_level_designs"].append(hld.model_dump())
        self.hld_counter += 1
        
        return {
            "high_level_designs": state["high_level_designs"],
            "current_hld_id": hld.id,
            "current_stage": DesignStage.HLD_REVIEW,
            "messages": [
                f"Application Architect: Created HLD v1 (ID: {hld.id})",
                "Submitted to Senior Architect for review."
            ]
        }
    
    def _revise_hld(self, state: State) -> Dict:
        """Revise HLD based on feedback"""
        print_state(state)
        logger.info(f"Revise HLD based on feedback")
        logger.info(f"state.get(hld_iteration) == {state.get('hld_iteration', 1)}")
        # state["hld_counter"] +=1
        feedback = state.get("current_feedback", "")
        
        # Get current HLD
        logger.info(f"Current HLD ID: {state['current_hld_id']}")
        hlds = state.get("high_level_designs", [])
        # logger.info(f"HLDs: {hlds}")

        current_hld_dict = max(hlds, key=lambda x: x["version"])
        logger.info(f"Current HLD: {current_hld_dict}")
        
        if not current_hld_dict:
            return {"current_stage": DesignStage.HLD_CREATION}
        
        current_hld = HighLevelDesign(**current_hld_dict)
        
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Revise the High-Level Design based on Senior Architect feedback:
            
            CURRENT HLD (v{current_hld.version}):
            {current_hld.high_level_design}
            
            FEEDBACK FROM SENIOR ARCHITECT:
            {feedback}
            
            Create a revised version of the HLD addressing the feedback.
            Focus on the key issues raised while maintaining the overall architecture.
            Make sure each and every feedback or comment is addressed.
            Provide the complete revised HLD document.
            """)
        ]
        
        response = self.llm.invoke(messages)
        # logger.info(f"response of the llm revise hld ---{response.content}")
        # Create revised HLD
        revised_hld = HighLevelDesign(
            id=current_hld.id,  # Keep same ID
            backlog_id=current_hld.backlog_id,
            high_level_design=response.content,
            version=current_hld.version + 1,
            status="under_review",
            created_by="application_architect",
        )
        
        # logger.info(f"revised hld ----{revised_hld}")
        if "high_level_designs" not in state:
            state["high_level_designs"] = []
        state["high_level_designs"].append(revised_hld.model_dump())
        # Update HLD in list

        # updated_hlds = []
        # for h in hlds:
        #     if h["id"] == current_hld.id:
        #         updated_hlds.append(revised_hld.model_dump())
        #     else:
        #         updated_hlds.append(h)
        
        logger.info(f"Revise HLD in the else...")
        # Check if too many iterations
        if state.get("hld_iteration", 0) >= state["max_hld_lld_iteration"]:  # After 2 revisions, flag for PM
            logger.info(f"Flagging for PM intervention due to multiple revisions.")

            latest_item = max(state["high_level_designs"], key=lambda x: x["version"])
            latest_item["status"] = "approved"

            logger.info(f"updated hlds -----> {state['high_level_designs']}")

            return {
                "high_level_designs": state["high_level_designs"],
                "current_stage": DesignStage.HLD_REVISION,
                "needs_pm_intervention": True,
                "messages": [
                    f"Project Manager: HLD approved. Initiating LLD phase.",
                    f"Iteration {state.get('hld_iteration', 1)}",
                    f"Flagging for PM intervention due to multiple revisions."
                ]
            }
        else:
            logger.info(f"HLD iteration: {state.get('hld_iteration', 1)}")
            return {
                "high_level_designs": state["high_level_designs"],
                "current_stage": DesignStage.HLD_REVIEW,
                "hld_iteration": state.get("hld_iteration", 1)+1,
                "messages": [
                    f"Application Architect: Revised HLD to v{revised_hld.version}",
                    f"Addressed feedback from Senior Architect",
                    f"Resubmitted for review (Iteration {state.get('hld_iteration', 1)})"
                ],
            }
    
    def _create_lld(self, state: State) -> Dict:
        """Create Low-Level Design based on approved HLD"""
        logger.info("Creating LLD")
        # Get approved HLD
        logger.info("Getting approved HLD")
        hlds = state.get("high_level_designs", [])

        # logger.info(f"HLDs: {hlds}")
        approved_hld_dict = max(hlds, key=lambda x: x["version"])
        logger.info(f"Approved HLD version: {approved_hld_dict['version']}")

        if not approved_hld_dict:
            return {
                "current_stage": DesignStage.HLD_CREATION,
                "messages": ["Application Architect: No approved HLD found for LLD creation."]
            }
        approved_hld = HighLevelDesign(**approved_hld_dict)

        ##Print state
        print_state(state)

        # logger.info(f"Approved HLD: {approved_hld}")
        # backlog = state["pruned_backlog"]  ## original code
        backlog_epic  = state["current_epic"]
        logger.info(f"Backlog Epic id : {backlog_epic.epic_id}")
        self.lld_counter = state["current_epic_index"]
        # Determine how many LLDs to create (based on HLD complexity)
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Create a detailed Low-Level Design based on the approved High-Level Design and the backlog epic.
            
            APPROVED HLD:
            {approved_hld.high_level_design}
            
            BACKLOG ITEM:
            backlog: {backlog_epic}
            
            The LLD should include:
            1. Start with the EPIC id and description from the backlog. 
            2. Detailed Component Specifications
            3. Class/Function Designs with signatures
            4 Database Schema Definitions (if applicable)
            5. API Endpoint Specifications (if applicable)
            6. Error Handling Strategies
            7. Testing Approach
            8. Integration Details with other components
            
            Make this detailed enough for senior developers to implement.
            Avoid any extra or unnecessary text or symbols in the output.
            """)
        ]
        
        response = self.llm.invoke(messages)
        logger.info(f"response of the llm create lld ---{response.content}")

        # Create LLD object
        lld = LowLevelDesign(
            id=self.lld_counter,
            backlog_id=state["backlog_id"],
            high_level_design_id=approved_hld.id,
            low_level_design=response.content,
            epic_id=backlog_epic.epic_id,
            version=1,
            status="under_review",
            created_by="application_architect"
        )
        if "low_level_designs" not in state:
            state["low_level_designs"] = []
        state["low_level_designs"].append(lld.model_dump())


        return {
            "low_level_designs": state["low_level_designs"],
            "current_lld_id": lld.id,
            "current_stage": DesignStage.LLD_REVIEW,
            "messages": [
                f"Application Architect: Created LLD v1 (ID: {lld.id})",
                f"Based on HLD ID: {approved_hld.id}",
                "Submitted to Senior Architect for review."
            ]
        }

    def _revise_lld(self, state: State) -> Dict:
        """Revise LLD based on feedback"""
        logger.info("Revise LLD")
        feedback = state.get("current_feedback", "")
        
        # Get current LLD
        logger.info(f"current lld id ---{state['current_lld_id']}")
        llds = state.get("low_level_designs", [])
        logger.info(f"length of low level designs ---{len(llds)}")
        current_lld_dict = None
        for item in llds:
            # logger.info(f"low level design ---{item}")
            if item["id"] == state['current_lld_id']:
                current_lld_dict = item
                break

       
        if not current_lld_dict:
            return {"current_stage": DesignStage.LLD_CREATION}
        
        current_lld = LowLevelDesign(**current_lld_dict)
        logger.info(f"current lld ---{current_lld}")
        
        # Get related HLD for context
        hlds = state.get("high_level_designs", [])
        # logger.info(f"high level designs ---{hlds}")
        related_hld_dict = max(hlds, key=lambda x: x["version"])
        # logger.info(f"related hld dict ---{related_hld_dict}")
        related_hld = HighLevelDesign(**related_hld_dict) if related_hld_dict else None
        # logger.info(f"related hld ---{related_hld}")
        
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Revise the Low-Level Design based on Senior Architect feedback:
            
            RELATED HLD:
            {related_hld.high_level_design if related_hld else 'Not available'}
            
            CURRENT LLD (v{current_lld.version}):
            {current_lld.low_level_design}
            
            FEEDBACK FROM SENIOR ARCHITECT:
            {feedback}
            
            Create a revised version of the LLD addressing the feedback.
            Ensure it aligns with the HLD while fixing the specific issues raised.
            
            Provide the complete revised LLD document.
            Ensure extra text and other symbols are avoided 
            """)
        ]
        
        response = self.llm.invoke(messages)
        logger.info(f"response of the llm revise lld ---{response.content}")
        
        # Create revised LLD
        revised_lld = LowLevelDesign(
            id=current_lld.id,  # Keep same ID
            backlog_id=current_lld.backlog_id,
            high_level_design_id=current_lld.high_level_design_id,
            low_level_design=response.content,
            epic_id=current_lld.epic_id,
            version=current_lld.version + 1,
            status="under_review",
            created_by="application_architect",
        )
        
        # # Update LLD in list
        updated_llds = []
        for l in llds:
            if l["id"] == current_lld.id:
                l = revised_lld.model_dump()
                updated_llds.append(l)
            else:
                updated_llds.append(l)
        logger.info(f"length of updated llds ---{len(updated_llds)}")
        # state["low_level_designs"] = updated_llds

        if state.get("lld_iteration", 1) >= state["max_hld_lld_iteration"]:  # After 2 revisions, flag for PM
            logger.info(f"Flagging for PM intervention due to multiple revisions in LLD.")
              
            latest_lld = max((i for i in updated_llds if i["id"]== revised_lld.id), key=lambda x: x["version"])
            latest_lld["status"] = "approved"

            return {
                "low_level_designs": updated_llds,
                "current_stage": DesignStage.LLD_REVISION,
                "current_epic_index": state.get("current_epic_index", 0),
                "needs_pm_intervention": True,
                "messages": [
                    f"Project Manager: LLD Approved for v{revised_lld.version}",
                    f"Iteration {state.get('lld_iteration', 1)}",
                    f"Flagging for PM intervention due to multiple revisions."
                ]
            }
        else:
            return {
                "low_level_designs": updated_llds,
                "current_stage": DesignStage.LLD_REVIEW,
                "lld_iteration": state.get("lld_iteration", 1) + 1,
                "messages": [
                    f"Application Architect: Revised LLD to v{revised_lld.version}",
                    f"Addressed feedback from Senior Architect",
                    f"Resubmitted for review (Iteration {state.get('lld_iteration', 1) + 1})"
                ]
            }


class SeniorArchitectAgent(BaseAgent):
    def __init__(self, strictness: float = 0.7):
        super().__init__("senior_architect")
        logger.info(f"Senior Architect Agent initialized")
        self.strictness = strictness  # 0.0 = lenient, 1.0 = strict
    
    def process(self, state: State) -> Dict:
        """Senior Architect review logic"""
        logger.info(f"Senior Architect Agent processing")
        logger.info(f"current stage ---{state['current_stage']}")
        if state["current_stage"] == DesignStage.HLD_REVIEW:
            return self._review_hld(state)
        
        elif state["current_stage"] == DesignStage.LLD_REVIEW:
            return self._review_lld(state)
        
        return {}
    
    def _review_hld(self, state: State) -> Dict:
        """Review High-Level Design"""
        logger.info(f"Reviewing High-Level Design")
        logger.info(f"state.get(hld_iteration) == {state['hld_iteration']}")
        hlds = state.get("high_level_designs", [])
        # logger.info(f"high level designs ---{hlds}")
        current_hld_dict = max(hlds, key=lambda x: x["version"])
        logger.debug(f"current hld dict ---{current_hld_dict}")
        
        if not current_hld_dict:
            return {"current_stage": DesignStage.HLD_CREATION}
        
        current_hld = HighLevelDesign(**current_hld_dict)
        logger.debug(f"current hld ---{current_hld}")
        
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Review this High-Level Design:
            
            HLD Version: {current_hld.version}
            Created by: {current_hld.created_by}
            
            DESIGN DOCUMENT:
            {current_hld.high_level_design}
            
            Provide a thorough review with:
            1. Overall assessment
            2. Specific issues found (with severity: critical/major/minor)
            3. Missing elements
            4. Architecture concerns
            5. Recommendations for improvement
            
            Also decide whether to:
            - APPROVE: Design is good, move to LLD phase
            - REVISE: Needs specific changes (list them clearly)
            
            Be constructive but thorough. Your strictness level: {self.strictness}
            
            Format your response as:
            ASSESSMENT: [brief assessment]
            ISSUES:
            1. [issue 1 with severity]
            2. [issue 2 with severity]
            ...
            DECISION: [APPROVE/REVISE]
            FEEDBACK: [Detailed feedback for the architect]
            """)
        ]
        
        response = self.llm.invoke(messages)
        logger.debug(f"response of the llm review hld ---{response.content}")
        
        # Parse response
        decision, feedback = self._parse_review_response(response.content)
        # logger.debug(f"decision and feedback ---{decision}, {feedback}")
        
        # Determine next stage
        if decision == "APPROVE":
            # Update HLD status
            updated_hlds = []
            for h in hlds:
                if h["version"] == current_hld.version:
                    h["status"] = "approved"
                    h["reviewed_by"] = "senior_architect"
                updated_hlds.append(h)
            
            return {
                "high_level_designs": updated_hlds,
                "current_stage": DesignStage.HLD_APPROVED,
                "hld_approved": True,
                "messages": [
                    f"Senior Architect: APPROVED HLD v{current_hld.version}",
                    f"Assessment: {feedback[:100]}...",
                    f"Moving to next phase."
                ]
            }
        
        else:  # REVISE
            logger.info(f"Specific feedback provided to Application Architect.")
            return {
                "current_stage": DesignStage.HLD_REVISION,
                "current_feedback": feedback,
                "reviewed_by": "senior_architect",
                "reviewed_at": datetime.now().isoformat(),
                "messages": [
                    f"Senior Architect: REVISE needed for HLD v{current_hld.version}",
                    f"Specific feedback provided to Application Architect."
                ]
            }
    
    def _review_lld(self, state: State) -> Dict:
        """Review Low-Level Design"""

        ## print state
        print_state(state)

        logger.info(f"Reviewing Low-Level Design")
        llds = state.get("low_level_designs", [])
        logger.info(f"length of low level designs ---{len(llds)}")
        current_lld_dict = None
        for item in llds:
            # logger.info(f"low level design ---{item}")
            if item["id"] == state['current_lld_id']:
                current_lld_dict = item
                break



        # current_lld_dict = max((i for i in llds if i.id==state["current_lld_id"]), key=lambda x: x.version)
        logger.debug(f"current lld dict ---{current_lld_dict}")
        
        if not current_lld_dict:
            return {"current_stage": DesignStage.LLD_CREATION}
        
        current_lld = LowLevelDesign(**current_lld_dict)
        # logger.info(f"current lld ---{current_lld}")
        
        # Get related HLD for context
        hlds = state.get("high_level_designs", [])
        # logger.info(f"high level designs ---{hlds}")
        related_hld_dict = max(hlds, key=lambda x: x["version"])
        # logger.info(f"related hld dict ---{related_hld_dict}")
        related_hld = HighLevelDesign(**related_hld_dict) if related_hld_dict else None
        logger.debug(f"related hld ---{related_hld}")
        
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Review this Low-Level Design against its High-Level Design:
            
            LLD Version: {current_lld.version}
            Based on HLD ID: {current_lld.high_level_design_id}
            
            RELATED HLD:
            {related_hld.high_level_design if related_hld else 'Not available'}
            
            LLD DOCUMENT:
            {current_lld.low_level_design}
            
            Provide a thorough review with focus on:
            1. Consistency with HLD
            2. Technical completeness
            3. Implementation feasibility
            4. Missing details
            5. Code quality considerations
            6. Avoid cosmetic feedback
            
            Also decide whether to:
            - APPROVE: LLD is ready for implementation
            - REVISE: Needs specific changes
            
            Be detailed and specific. Your strictness level: {self.strictness}
            
            Format your response as:
            ASSESSMENT: [brief assessment]
            ISSUES:
            1. [issue 1 with severity]
            2. [issue 2 with severity]
            ...
            DECISION: [APPROVE/REVISE]
            FEEDBACK: [Detailed feedback for the architect]
            """)
        ]
        
        response = self.llm.invoke(messages)
        logger.info(f"response of the llm review lld ---{response.content}")
        # Parse response
        decision, feedback = self._parse_review_response(response.content)
        
        # Determine next stage
        if decision == "APPROVE":
            # Update LLD status
            updated_llds = []
            for l in llds:
                if l["id"] == state["current_lld_id"]:
                    if l["version"] == current_lld.version:
                        l["status"] = "approved"
                        l["reviewed_by"] = "senior_architect"
                updated_llds.append(l)
            
            return {
                "low_level_designs": updated_llds,
                "current_stage": DesignStage.LLD_APPROVED,
                "lld_approved": True,
                "reviewed_by": "senior_architect",
                "reviewed_at": datetime.now().isoformat(),
                "messages": [
                    f"Senior Architect: APPROVED LLD v{current_lld.version}",
                    f"Assessment: {feedback[:100]}...",
                    f"Design phase complete."
                ]
            }
        
        else:  # REVISE
            logger.info(f"Revise LLD in the else...")
            logger.info(f"Specific feedback provided to Application Architect.")
            return {
                "current_stage": DesignStage.LLD_REVISION,
                "current_feedback": feedback,
                "reviewed_by": "senior_architect",
                "reviewed_at": datetime.now().isoformat(),
                "messages": [
                    f"Senior Architect: REVISE needed for LLD v{current_lld.version}",
                    f"Iteration {state.get('lld_iteration', 1)}",
                    f"Specific feedback provided to Application Architect."
                ]
            }
    
    def _parse_review_response(self, response: str) -> tuple[str, str]:
        """Parse review response to extract decision and feedback"""
        logger.info(f"Parsing review response -------------------------")
        lines = response.split('\n')
        decision = "REVISE"  # Default to revise for safety
        feedback = response
        
        for line in lines:
            if line.startswith("DECISION:"):
                decision = line.replace("DECISION:", "").strip()
            elif line.startswith("FEEDBACK:"):
                feedback = line.replace("FEEDBACK:", "").strip()
        
        logger.debug(f"Decision and feedback ---{decision}, {feedback}")
        return decision, feedback