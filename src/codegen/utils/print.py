from codegen.models.userstories import State
from codegen.utils.logger import get_logger
import json

logger = get_logger(__name__)


def print_state(state: State):
    logger.info(f"Printing Current state:")
    logger.info(f"backlog id : {state.get('backlog_id')}")
    logger.info(f"project id : {state.get('project_id')}")
    # logger.info(state.get("product_backlog"))
    # logger.info(state.get("pruned_backlog"))
    # logger.info(f"high_level_designs : {state.get('high_level_designs')}")
    logger.info(f"low_level_designs : {state.get('low_level_designs')}")
    logger.info(f"current_hld_id : {state.get('current_hld_id')}")
    logger.info(f"current_lld_id : {state.get('current_lld_id')}")
    logger.info(f"current_stage : {state.get('current_stage')}")
    logger.info(f"should_continue : {state.get('should_continue')}")
    logger.info(f"hld_iteration : {state.get('hld_iteration')}")
    logger.info(f"lld_iteration : {state.get('lld_iteration')}")
    logger.info(f"max_hld_lld_iteration : {state.get('max_hld_lld_iteration')}")
    logger.info(f"max_epic_count : {state.get('max_epic_count')}")
    logger.info(f"current_epic : {state.get('current_epic')}")
    logger.info(f"current_epic_index : {state.get('current_epic_index')}")