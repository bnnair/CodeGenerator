from pathlib import Path
import sys
import os, json

print(Path(__file__).parent.parent)
sys.path.insert(0, str(Path(__file__).parent.parent))
from codegen.utils.logger import get_logger
from codegen.models.database import CodeDatabase
from codegen.workflow import DesignReviewWorkflow
from codegen.utils.print import print_state

from codegen.models.userstories import State, UserStory, ProductBacklog, ProductBacklogPruned, Epics, DesignStage



logger = get_logger(__name__)


class CodeGenerator():
    def __init__(self):
        self.db = CodeDatabase()
    
    def get_product_backlog_db(self, state:State, backlog_id:int = None):
        ## Get the latest backlog id,if backlog id is not passed 
        logger.info(f"getting the product backlog from the database")
        try:
            if backlog_id is None:
                rowid = self.db.get_latest_backlog_id()
                backlog_id = rowid[0]
                project_id = rowid[1]
                logger.info(f"Latest backlog id: {backlog_id}")

            state["backlog_id"] = backlog_id
            state["project_id"] = project_id

            backlog = self.db.get_backlog_item(backlog_id)
            backlog_dict = backlog["backlog_content"]
            logger.info(f"type of backlog dict ---{type(backlog_dict)}")
            # logger.info(f"backlog_dict -----{backlog_dict}")
            if backlog:
                logger.info(f"Retrieved backlog {backlog_id}")
                backlog_dict1 = json.loads(backlog_dict)
                logger.info(f"type of backlog dict1--{type(backlog_dict1)}")
                backlog_dict1 = ProductBacklog(**backlog_dict1)
                # logger.info(f"Backlog retrieved successfully {backlog_dict1}")
                logger.info(f"type of backlog dict1--{type(backlog_dict1)}")
                state["product_backlog"] = backlog_dict1
                return backlog_dict1
            else:
                logger.warning(f"Backlog {backlog_id} not found")
                return None
        except Exception as e:
            logger.error(f"Failed to retrieve backlog: {str(e)}")
            return None


    def get_pruned_backlog(self, state:State, backlog: ProductBacklog):
        ## GEt the pruned backlog from the backlog
        logger.info(f"getting the pruned backlog..........")
        # logger.info(f"Pruning backlog {backlog}")
        pruned_backlog = ProductBacklogPruned(**backlog.model_dump())
        # logger.info(f"Pruned backlog retrieved successfully {pruned_backlog.model_dump_json(indent=2)}")
        state["pruned_backlog"] = pruned_backlog
        return pruned_backlog



    def get_product_backlog_json(self, state:State):
        try:
            backlog_path = os.path.join(Path(__file__).parent, 'database', 'backlog.json')
            # Open the file in read mode ('r') using a context manager
            with open(backlog_path, 'r') as file:
                # Deserialize the JSON data from the file into a Python dictionary
                backlog_data = json.load(file)
            
            logger.info(f"Retrieved backlog {backlog_data}")
            backlog_data = ProductBacklog(**backlog_data)
            state["product_backlog"] = backlog_data

            return backlog_data

        except FileNotFoundError:
            logger.info("Error: The file 'data.json' was not found.")
        except json.JSONDecodeError:
            logger.info("Error: Failed to decode JSON from the file (invalid JSON format).")
        except Exception as e:
            logger.info(f"Error: {str(e)}") 

def main():
    logger.info(f"Starting main function")
    state = State()
    state["hld_iteration"] = 1
    state["lld_iteration"] = 1
    state["max_hld_lld_iteration"] = 2
    state["current_epic_index"] = 0
    state["current_stage"] = DesignStage.BACKLOG
    state["should_continue"] = True
    state["high_level_designs"] = []
    state["low_level_designs"] = []

    code_generator = CodeGenerator()
    backlog = code_generator.get_product_backlog_db(state)

    pruned_backlog = code_generator.get_pruned_backlog(state, backlog)

    print_state(state)

    # Create and run workflow
    runner = DesignReviewWorkflow()

    ## 1. Start with a new workflow
    final_state = runner.start_or_resume_workflow(
            thread_id = "code_generator_design_workflow",
            initial_state = state
    )
    
  
    
    # ## 2. Resume an existing workflow
    # final_state = runner.start_or_resume_workflow(
    #         thread_id = "code_generator_design_workflow"
    # )


    if final_state:

        # Debug database AFTER running
        logger.info("Checking database AFTER run...")
        runner.debug_database()

        # Generate report
        report = runner.generate_report(final_state)
    
        logger.info("\n" + "=" * 60)
        logger.info("DESIGN WORKFLOW REPORT")
        logger.info("=" * 60)
        
        logger.info(f"\n Summary:")
        logger.info(f"  Total Steps: {report['summary']['total_steps']}")
        logger.info(f"  HLD Iterations: {report['summary']['hld_iterations']}")
        logger.info(f"  LLD Iterations: {report['summary']['lld_iterations']}")
        logger.info(f"  Feedback Cycles: {report['summary']['total_feedback_cycles']}")
        logger.info(f"  PM Interventions: {report['summary']['pm_interventions']}")
        logger.info(f"  Final Status: {'COMPLETED' if final_state['current_stage'] == DesignStage.COMPLETED else 'INCOMPLETE'}")
        
        logger.info(f"\n High-Level Designs:")
        for hld_info in report["high_level_designs"]:
            status_icon = "APPROVED" if hld_info["status"] == "approved" else "INCOMPLETE"
            logger.info(f"  {status_icon} HLD {hld_info['id']} (v{hld_info['version']}): {hld_info['status'].upper()}")
            logger.info(f"    Feedback cycles: {hld_info['feedback_cycles']}")
            logger.info(f"    Created by: {hld_info['created_by']}")
            logger.info(f"    Reviewed by: {hld_info.get('reviewed_by', 'Not reviewed')}")
        
        logger.info(f"\n Low-Level Designs:")
        for lld_info in report["low_level_designs"]:
            status_icon = "APPROVED" if lld_info["status"] == "approved" else "INCOMPLETE"
            logger.info(f"  {status_icon} LLD {lld_info['id']} (v{lld_info['version']}): {lld_info['status'].upper()}")
            logger.info(f"    Based on HLD: {lld_info['based_on_hld']}")
            logger.info(f"    Feedback cycles: {lld_info['feedback_cycles']}")
        
        ## Close database connection
        runner.close()
    else:
        logger.error("Workflow failed to run")


if __name__ == "__main__":
    main()