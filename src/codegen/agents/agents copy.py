from langchain_core.messages import HumanMessage, SystemMessage
from langgraph.graph import StateGraph, END
from typing import Callable, Dict
from codegen.services.llm_service import LLMService
from codegen.models.userstories import AgentRole, DevelopmentStage, Defect, State
import json

class BaseAgent:
    """Base agent with common functionality"""
    
    def __init__(self, role: AgentRole):
        self.role = role
        llm_service = LLMService()
        self.llm = llm_service.get_model(
            model_type="mistral",
            provider_name="openrouter", 
            temperature=0.7
        )
        self.system_prompt = self._get_system_prompt()
    
    def _get_system_prompt(self) -> str:
        """Get role-specific system prompt"""
        prompts = {
            AgentRole.PROJECT_MANAGER: """You are a Project Manager overseeing software development.
            Your responsibilities:
            1. Provide clear product backlog to architects
            2. Coordinate between different roles
            3. Ensure project stays on track
            4. Communicate requirements clearly""",

            AgentRole.APPLICATION_ARCHITECT: """You are a Software Application Architect.
            Your responsibilities:
            1. Create High-Level Design (HLD) from the product backlog, if you get product backlog in the context
            2. Create Low-Level Design (LLD) from the HLD, if you get HLD in the context
            3. The document should include the whole tech stack as well
            4. Ensure designs are scalable, implementable and maintainable
            5. Address technical constraints and trade-offs""",  

            AgentRole.SENIOR_ARCHITECT_REVIEWER: """You are a Senior Software Architect.
            Your responsibilities:
            1. Review the HLD or LLD created by the Application Architect. You may get only one document at a time.
            2. Provide feedback and suggestions for improvement
            3. Ensure designs are scalable, implementable and maintainable
            4. Address technical constraints and trade-offs""",

            AgentRole.TEAM_LEADER: """You are a Team Leader managing senior developers.
            Your responsibilities:
            1. Break down epics into developer assignments
            2. Merge code from multiple developers
            3. Coordinate testing and defect management
            4. Ensure code quality and standards
            5. Assign defect fixes to appropriate developers""",
            
            AgentRole.SENIOR_DEVELOPER: """You are a Senior Python Developer.
            Your responsibilities:
            1. Implement assigned epics with high-quality code based on the HLD and LLD documents
            2. Only use the tech stack that is provided in the documents
            3. Follow coding standards and best practices
            4. Fix defects assigned to you
            5. Write clean, maintainable, and tested code""",
            
            # AgentRole.TESTER: """You are a Software Tester.
            # Your responsibilities:
            # 1. Create and execute test cases
            # 2. Report defects with clear reproduction steps
            # 3. Verify defect fixes
            # 4. Ensure code meets quality standards"""
        }
        return prompts.get(self.role, "")
    
    def process(self, state: State, **kwargs) -> Dict:
        """Process state and return updates"""
        raise NotImplementedError

class ProjectManagerAgent(BaseAgent):
    def __init__(self):
        super().__init__(AgentRole.PROJECT_MANAGER)
    
    def process(self, state: State) -> Dict:
        """Project Manager logic"""
        logger.info(f"inside the process method of ProjectManagerAgent")
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Product Backlog to provide:
            {state['pruned_backlog'].model_dump_json(indent=2)}
            
            Current Stage: {state['current_stage']}
            Your tasks:
            1. If in backlog stage, provide the product backlog to Application Architect for High level design
            2. If High level design is completed, provide it to Senior Architect for review.
            3. If High level design is rejected by Senior Architect, provide it back to Application Architect for revision 
               along with the feedback.
            4. If High level design is approved by Senior Architect, provide it to Application Architect for Low level design
            5. If Low level design is completed, provide it to Senior Architect for review.
            6. If Low level design is rejected by Senior Architect, provide it back to Application Architect for revision 
               along with the feedback.
            7. If Low level design is approved by Senior Architect, provide it to Team Leader for development
            8. Track overall progress
            """)
        ]
        current_stage = None
        logger.info(f"human message prompt: {messages}")
        response = self.llm.invoke(messages)

        if state["current_stage"] == DevelopmentStage.BACKLOG:
            current_stage = DevelopmentStage.HIGH_LEVEL_DESIGN 
        elif state["current_stage"] == DevelopmentStage.HIGH_LEVEL_DESIGN:
            current_stage = DevelopmentStage.SENIOR_ARCHITECT_REVIEW
        elif state["current_stage"] == DevelopmentStage.SENIOR_ARCHITECT_REVIEW:
            current_stage = DevelopmentStage.LOW_LEVEL_DESIGN
        elif state["current_stage"] == DevelopmentStage.LOW_LEVEL_DESIGN:
            current_stage = DevelopmentStage.SENIOR_ARCHITECT_REVIEW
        elif state["current_stage"] == DevelopmentStage.SENIOR_ARCHITECT_REVIEW:
            current_stage = DevelopmentStage.DEVELOPMENT

        updates = {
            "messages": [f"Project Manager: {response.content}"],
            "current_stage": current_stage
        }

        # if state["current_stage"] == DevelopmentStage.BACKLOG:
        #     updates["project_requirements"] = response.content

        logger.info(f"updates in project manager --: {updates}")
        return updates

class ApplicationArchitectAgent(BaseAgent):
    def __init__(self):
        super().__init__(AgentRole.APPLICATION_ARCHITECT)
    
    def process(self, state: State) -> Dict:
        """Senior Architect logic - creates HLD and LLD"""
        logger.info(f"inside the process method of ApplicationArchitectAgent")
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Create technical designs based on these requirements:

            Product Backlog:
            {state['pruned_backlog'].model_dump_json(indent=2)}
            
            Create:
            1. High-Level Design (System architecture, components, interfaces) as markdown format
            2. save it to 
            """)
        ]
        logger.info(f"human message prompt: {messages}")
        response = self.llm.invoke(messages)
        logger.info(f"response: {response}")
        # Parse response to extract HLD and LLD (simplified)
        # In real implementation, use structured output or parsing
        design_parts = response.content.split("\n\n")

        logger.info(f"design parts: {design_parts}")
        logger.info(f"current stage: {state['current_stage']}")
        return {
            "high_level_design": design_parts[0] if len(design_parts) > 0 else response.content,
            "low_level_design": design_parts[1] if len(design_parts) > 1 else response.content,
            "messages": [f"Application Architect: Created HLD and LLD"],
            "application_architect_assigned": True,
            "current_stage": DevelopmentStage.SENIOR_ARCHITECT_REVIEW
        }

class SeniorArchitectAgent(BaseAgent):
    def __init__(self):
        super().__init__(AgentRole.SENIOR_ARCHITECT_REVIEWER)
    
    def process(self, state: State) -> Dict:
        """Senior Architect logic - reviews HLD and LLD"""
        logger.info(f"inside the process method of SeniorArchitectAgent")
        messages = [
            SystemMessage(content=self.system_prompt),
            HumanMessage(content=f"""
            Review these technical designs:
            
            High-Level Design:
            {state['high_level_design']}
            
            Low-Level Design:
            {state['low_level_design']}
            
            Provide feedback and suggestions for improvement.
            If the designs are approved, change the current stage to Development.
            If the designs are rejected, change the current stage to Design and provide feedback for revision.
            """)
        ]
        logger.info(f"human message prompt: {messages}")
        response = self.llm.invoke(messages)
        logger.info(f"response: {response}")
        logger.info(f"current stage: {state['current_stage']}")
        return {
            "messages": [f"Senior Architect: {response.content}"],
            "senior_architect_assigned": True,
            "current_stage": DevelopmentStage.DEVELOPMENT if "approved" in response.content.lower() else DevelopmentStage.DESIGN
        }

class TeamLeaderAgent(BaseAgent):
    def __init__(self):
        super().__init__(AgentRole.TEAM_LEADER)
        self.developer_count = 3  # Number of senior developers
    
    def process(self, state: State) -> Dict:
        """Team Leader logic"""
        logger.info(f"inside the process method of TeamLeaderAgent")
        # if state["current_stage"] == DevelopmentStage.DEVELOPMENT:
        #     return self._assign_epics(state)
        # elif state["current_stage"] == DevelopmentStage.TESTING:
        #     return self._merge_code(state)
        # elif state["current_stage"] == DevelopmentStage.DEFECT_FIXING:
        #     return self._assign_defects(state)
        
        return {}
    
    def _assign_epics(self, state: State) -> Dict:
        """Break down work and assign to developers"""
        # messages = [
        #     SystemMessage(content=self.system_prompt),
        #     HumanMessage(content=f"""
        #     Designs provided:
        #     HLD: {state['high_level_design'][:500]}...
        #     LLD: {state['low_level_design'][:500]}...
            
        #     Epics to assign to {self.developer_count} senior developers.
        #     Create clear assignments for each developer.
        #     """)
        # ]
        
        # response = self.llm.invoke(messages)
        
        # # Create epics (simplified - in reality would parse from response)
        # epics = []
        # for i, item in enumerate(state["product_backlog"]):
        #     epics.append({
        #         "id": f"epic_{i}",
        #         "title": item.get("title", f"Epic {i}"),
        #         "description": item.get("description", ""),
        #         "assigned_developer": f"dev_{(i % self.developer_count) + 1}",
        #         "status": DevelopmentStage.DEVELOPMENT,
        #         "code": None,
        #         "defects": [],
        #         "test_results": None
        #     })
        
        # return {
        #     "epics": epics,
        #     "team_leader_assigned": True,
        #     "developers_assigned": [f"dev_{i+1}" for i in range(self.developer_count)],
        #     "messages": [f"Team Leader: Assigned epics to {self.developer_count} developers"],
        #     "current_epic_index": 0
        # }
    
    def _merge_code(self, state: State) -> Dict:
        """Merge code from all developers"""
        # all_code = "\n\n".join([
        #     f"--- Developer {dev} ---\n{code}"
        #     for dev, code in state["individual_codes"].items()
        # ])
        
        # messages = [
        #     SystemMessage(content=self.system_prompt),
        #     HumanMessage(content=f"""
        #     Merge the following code from developers:
            
        #     {all_code}
            
        #     Create a unified, working codebase resolving any conflicts.
        #     Ensure consistency and proper integration.
        #     """)
        # ]
        
        # response = self.llm.invoke(messages)
        
        # return {
        #     "merged_code": response.content,
        #     "messages": ["Team Leader: Merged code from all developers"],
        #     "current_stage": DevelopmentStage.TESTING
        # }
    
    def _assign_defects(self, state: State) -> Dict:
        """Assign defects to appropriate developers"""
        # if not state["defects"]:
        #     return {"current_stage": DevelopmentStage.COMPLETED}
        
        # # Assign defects to developers based on epic ownership
        # defects = state["defects"]
        # for defect in defects:
        #     if defect["status"] == "open":
        #         # Find which developer worked on this epic
        #         for epic in state["epics"]:
        #             if epic["id"] == defect["epic_id"]:
        #                 defect["developer_assigned"] = epic["assigned_developer"]
        #                 defect["status"] = "in_progress"
        #                 break
        
        # return {
        #     "defects": defects,
        #     "messages": ["Team Leader: Assigned defects to developers"],
        #     "current_defect_index": 0
        # }

# class SeniorDeveloperAgent(BaseAgent):
#     def __init__(self, developer_id: str):
#         super().__init__(AgentRole.SENIOR_DEVELOPER)
#         self.developer_id = developer_id
    
#     def process(self, state: State) -> Dict:
#         """Senior Developer logic"""
#         # Get assigned epics
#         assigned_epics = [
#             epic for epic in state["epics"]
#             if epic["assigned_developer"] == self.developer_id
#             and epic["status"] == DevelopmentStage.DEVELOPMENT
#         ]
        
#         # Get assigned defects
#         assigned_defects = [
#             defect for defect in state.get("defects", [])
#             if defect.get("developer_assigned") == self.developer_id
#             and defect.get("status") == "in_progress"
#         ]
        
#         if assigned_defects:
#             return self._fix_defect(state, assigned_defects[0])
#         elif assigned_epics:
#             return self._develop_epic(state, assigned_epics[0])
        
#         return {}
    
#     def _develop_epic(self, state: State, epic: Epic) -> Dict:
#         """Develop code for an epic"""
#         messages = [
#             SystemMessage(content=self.system_prompt),
#             HumanMessage(content=f"""
#             Develop code for this epic:
            
#             Title: {epic['title']}
#             Description: {epic['description']}
            
#             Technical Designs:
#             HLD: {state['high_level_design'][:300]}...
#             LLD: {state['low_level_design'][:300]}...
            
#             Write clean, production-ready Python code.
#             Include proper error handling and documentation.
#             """)
#         ]
        
#         response = self.llm.invoke(messages)
        
#         # Update individual codes
#         individual_codes = state.get("individual_codes", {})
#         individual_codes[self.developer_id] = response.content
        
#         # Update epic status
#         epics = state["epics"]
#         for i, e in enumerate(epics):
#             if e["id"] == epic["id"]:
#                 epics[i]["code"] = response.content
#                 epics[i]["status"] = DevelopmentStage.TESTING
        
#         return {
#             "individual_codes": individual_codes,
#             "epics": epics,
#             "messages": [f"Developer {self.developer_id}: Developed code for {epic['title']}"]
#         }
    
#     def _fix_defect(self, state: State, defect: Defect) -> Dict:
#         """Fix an assigned defect"""
#         # Find related epic code
#         epic_code = ""
#         for epic in state["epics"]:
#             if epic["id"] == defect["epic_id"]:
#                 epic_code = epic.get("code", "")
#                 break
        
#         messages = [
#             SystemMessage(content=self.system_prompt),
#             HumanMessage(content=f"""
#             Fix this defect:
            
#             Defect: {defect['description']}
#             Severity: {defect['severity']}
            
#             Original code:
#             {epic_code}
            
#             Provide the fixed code with explanation of changes.
#             """)
#         ]
        
#         response = self.llm.invoke(messages)
        
#         # Update defect status
#         defects = state["defects"]
#         for i, d in enumerate(defects):
#             if d["id"] == defect["id"]:
#                 defects[i]["fix_code"] = response.content
#                 defects[i]["status"] = "fixed"
#                 break
        
#         # Update individual code
#         individual_codes = state.get("individual_codes", {})
#         individual_codes[self.developer_id] = response.content
        
#         return {
#             "defects": defects,
#             "individual_codes": individual_codes,
#             "messages": [f"Developer {self.developer_id}: Fixed defect {defect['id']}"]
#         }

# class TesterAgent(BaseAgent):
#     def __init__(self):
#         super().__init__(AgentRole.TESTER)
    
#     def process(self, state: State) -> Dict:
#         """Tester logic"""
#         if state["current_stage"] == DevelopmentStage.TESTING:
#             return self._test_merged_code(state)
#         elif state["current_stage"] == DevelopmentStage.DEFECT_FIXING:
#             return self._verify_defect_fixes(state)
        
#         return {}
    
#     def _test_merged_code(self, state: State) -> Dict:
#         """Test the merged code"""
#         messages = [
#             SystemMessage(content=self.system_prompt),
#             HumanMessage(content=f"""
#             Test this merged code:
            
#             {state['merged_code']}
            
#             Provide:
#             1. Test results (pass/fail)
#             2. Any defects found with severity
#             3. Steps to reproduce defects
#             4. Recommendations
            
#             Format as JSON with test_results and defects array.
#             """)
#         ]
        
#         response = self.llm.invoke(messages)
        
#         # Parse response (simplified)
#         try:
#             result = json.loads(response.content)
#         except:
#             result = {
#                 "test_results": {"overall": "needs_improvement"},
#                 "defects": [{"id": "defect_1", "description": "Parse error in test results", "severity": "high"}]
#             }
        
#         # Create defects from test results
#         defects = []
#         for i, defect in enumerate(result.get("defects", [])):
#             defects.append({
#                 "id": f"defect_{i}",
#                 "description": defect.get("description", "Unknown defect"),
#                 "severity": DefectSeverity(defect.get("severity", "medium")),
#                 "epic_id": self._find_related_epic(defect, state),
#                 "developer_assigned": None,
#                 "status": "open",
#                 "fix_code": None,
#                 "test_result": None
#             })
        
#         return {
#             "test_results": [result],
#             "defects": defects,
#             "messages": ["Tester: Completed testing, found {} defects".format(len(defects))],
#             "current_stage": DevelopmentStage.DEFECT_FIXING if defects else DevelopmentStage.COMPLETED
#         }
    
#     def _verify_defect_fixes(self, state: State) -> Dict:
#         """Verify defect fixes"""
#         defects = state["defects"]
#         for defect in defects:
#             if defect["status"] == "fixed" and not defect.get("test_result"):
#                 # Verify this fix
#                 messages = [
#                     SystemMessage(content=self.system_prompt),
#                     HumanMessage(content=f"""
#                     Verify this defect fix:
                    
#                     Original Defect: {defect['description']}
#                     Fixed Code: {defect['fix_code']}
                    
#                     Is the defect properly fixed? Provide verification result.
#                     """)
#                 ]
                
#                 response = self.llm.invoke(messages)
#                 defect["test_result"] = {"verified": "fix_verified" in response.content.lower()}
#                 defect["status"] = "verified" if defect["test_result"]["verified"] else "open"
        
#         # Check if all defects are verified
#         all_verified = all(d.get("status") == "verified" for d in defects if d.get("status") != "open")
        
#         return {
#             "defects": defects,
#             "current_stage": DevelopmentStage.COMPLETED if all_verified else DevelopmentStage.DEFECT_FIXING,
#             "messages": ["Tester: Verified defect fixes"]
#         }
    
#     def _find_related_epic(self, defect: Dict, state: State) -> str:
#         """Find which epic a defect relates to (simplified)"""
#         if state["epics"]:
#             return state["epics"][0]["id"]
#         return "epic_0"