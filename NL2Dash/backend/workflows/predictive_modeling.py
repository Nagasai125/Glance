"""
LangGraph workflow for PRISM Predictive Modeling.
Extracted from prism_api.py, refactored to use unified services.
"""
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional, TypedDict

from langgraph.graph import StateGraph, END

from backend.config import settings

logger = logging.getLogger("NL2Dash.PRISM")


class PredictiveModelingState(TypedDict):
    session_id: str
    task_description: str
    source_config: Dict[str, Any]
    data_context: str
    dataset_path: str
    data_profile: str
    ml_plan: Dict[str, Any]
    requirements_txt: str
    readme_md: str
    generated_code: str
    execution_log: str
    artifacts: Dict[str, str]
    error: Optional[str]
    step_log: List[str]
    correction_attempts: int


def build_predictive_modeling_graph(
    modeling_planner_agent,
    modeling_code_gen_agent,
    modeling_corrector_agent,
    data_analysis_service,
    code_executor_service,
    db_handler_class,
):
    """Build the LangGraph predictive modeling workflow using injected agents."""

    def plan_pipeline_node(state: PredictiveModelingState):
        state['step_log'].append("🧠 Planning ML pipeline with research...")
        source_type = "database" if state['source_config']['type'] != 'file' else 'file'
        plan_data = modeling_planner_agent.plan(state['task_description'], state['data_context'], source_type, state.get('data_profile', ''))
        return {
            "ml_plan": plan_data,
            "requirements_txt": plan_data.get("requirements_txt", ""),
            "readme_md": plan_data.get("readme_md", ""),
            "step_log": state['step_log']
        }

    def prepare_data_node(state: PredictiveModelingState):
        state['step_log'].append("📖 Preparing data for modeling pipeline...")
        config = state['source_config']
        if config['type'] != 'file':
            state['step_log'].append("...Source is a database. Executing SQL query from plan...")
            sql_query = state['ml_plan'].get('data_sql_query')
            if not sql_query:
                return {"error": "Planner Agent failed to generate the required SQL query."}
            try:
                db_handler = db_handler_class(config)
                df = db_handler.execute_query(sql_query)
                dataset_path = Path(settings.PROCESSED_DIR) / f"{state['session_id']}_modeling_dataset.csv"
                df.to_csv(dataset_path, index=False)
                state['step_log'].append(f"...Successfully saved query results to CSV: {dataset_path}")
                return {"dataset_path": str(dataset_path), "step_log": state['step_log']}
            except Exception as e:
                return {"error": f"Failed to execute SQL and create dataset: {e}"}
        else:
            state['step_log'].append("...Source is a file. Using it directly.")
            return {"dataset_path": config['path'], "step_log": state['step_log']}

    def analyze_dataset_node(state: PredictiveModelingState):
        state['step_log'].append("📊 Analyzing dataset structure and statistics...")
        profile = data_analysis_service.analyze_dataset(Path(state['dataset_path']))
        return {"data_profile": profile, "step_log": state['step_log']}

    def generate_code_node(state: PredictiveModelingState):
        state['step_log'].append("✍️ Generating ML pipeline code...")
        plan_str = state['ml_plan'].get('plan', str(state['ml_plan']))
        code = modeling_code_gen_agent.generate(plan_str, state['data_profile'])
        return {"generated_code": code, "step_log": state['step_log']}

    def execute_code_node(state: PredictiveModelingState):
        attempt = state.get('correction_attempts', 0)
        state['step_log'].append(f"🚀 Executing pipeline in sandbox (Attempt {attempt + 1})...")
        result = code_executor_service.run_ml_pipeline_code(
            state['generated_code'], state['requirements_txt'],
            state['readme_md'], Path(state['dataset_path']), state['session_id']
        )
        if not result['success']:
            state['step_log'].append("Execution failed. Error log captured.")
            return {"error": "ML pipeline execution failed.", "execution_log": result['log'], "step_log": state['step_log']}
        return {"execution_log": result['log'], "artifacts": result['artifacts'], "step_log": state['step_log'], "error": None}

    def correct_code_node(state: PredictiveModelingState):
        state['step_log'].append("🔧 Reflector agent is correcting the code...")
        corrected_code = modeling_corrector_agent.correct(state['generated_code'], state['execution_log'])
        return {"generated_code": corrected_code, "correction_attempts": state.get('correction_attempts', 0) + 1, "step_log": state['step_log']}

    def check_execution_result(state: PredictiveModelingState):
        if not state.get("error"):
            return "end"
        if state.get('correction_attempts', 0) >= settings.MAX_CORRECTION_ATTEMPTS:
            return "end_with_error"
        return "correct_code"

    def should_proceed_after_prepare(state: PredictiveModelingState):
        if state.get("error"):
            return END
        return "analyze_dataset"

    workflow = StateGraph(PredictiveModelingState)
    workflow.add_node("plan_pipeline", plan_pipeline_node)
    workflow.add_node("prepare_data", prepare_data_node)
    workflow.add_node("analyze_dataset", analyze_dataset_node)
    workflow.add_node("generate_code", generate_code_node)
    workflow.add_node("execute_code", execute_code_node)
    workflow.add_node("correct_code", correct_code_node)

    workflow.set_entry_point("plan_pipeline")
    workflow.add_conditional_edges(
        "plan_pipeline",
        lambda state: "prepare_data" if state['source_config']['type'] != 'file' else "analyze_dataset",
        {"prepare_data": "prepare_data", "analyze_dataset": "analyze_dataset"}
    )
    workflow.add_conditional_edges(
        "prepare_data", should_proceed_after_prepare,
        {"analyze_dataset": "analyze_dataset", END: END}
    )
    workflow.add_edge("analyze_dataset", "generate_code")
    workflow.add_edge("generate_code", "execute_code")
    workflow.add_conditional_edges("execute_code", check_execution_result, {
        "correct_code": "correct_code", "end": END, "end_with_error": END,
    })
    workflow.add_edge("correct_code", "execute_code")

    return workflow.compile()
