"""
LangGraph workflow for PRISM Data Insights.
Extracted from prism_api.py, refactored to use unified services.
"""
import logging
from typing import List, Dict, Any, Optional, TypedDict

from langgraph.graph import StateGraph, END

from backend.config import settings

logger = logging.getLogger("NL2Dash.PRISM")


class DataInsightsState(TypedDict):
    session_id: str
    question: str
    history: str
    data_source_config: Dict[str, Any]
    data_context: str
    summary: str
    router_decision: Dict[str, Any]
    sql_query: Optional[str]
    query_result: Optional[str]
    plot_code: Optional[str]
    plot_path: Optional[str]
    final_insight: str
    error: Optional[str]
    step_log: List[str]


def build_data_insights_graph(
    router_agent,
    sql_generator_agent,
    code_gen_agent,
    insights_agent,
    code_executor_service,
    db_handler_class,
):
    """Build the LangGraph data insights workflow using injected agents."""

    def route_node(state: DataInsightsState):
        logger.info(f"[{state['session_id']}] Routing question...")
        state['step_log'].append(f"🤔 Routing question: '{state['question']}'")
        source_type = "database" if state['data_source_config']['type'] != 'file' else 'file'
        decision = router_agent.route(state['question'], state['summary'], state['history'], source_type)
        state['step_log'].append(f"🗺️ Router plan: SQL Required=`{decision.get('requires_sql')}`, Plot Required=`{decision.get('requires_plot')}`")
        return {"router_decision": decision, "step_log": state['step_log']}

    def sql_generate_node(state: DataInsightsState):
        logger.info(f"[{state['session_id']}] Generating SQL...")
        question = state['router_decision'].get('contextualized_question', state['question'])
        state['step_log'].append(f"✍️ Generating SQL for question: '{question}'")
        dialect = state['data_source_config'].get('type', 'sqlite')
        query = sql_generator_agent.generate(question, state['data_context'], dialect)
        return {"sql_query": query, "step_log": state['step_log']}

    def sql_execute_node(state: DataInsightsState):
        logger.info(f"[{state['session_id']}] Executing SQL...")
        state['step_log'].append("⚙️ Executing SQL query...")
        try:
            db_handler = db_handler_class(state['data_source_config'])
            df = db_handler.execute_query(state['sql_query'])
            return {"query_result": df.to_markdown(index=False), "step_log": state['step_log']}
        except Exception as e:
            err_msg = f"❌ SQL Execution Failed: {e}"
            state['step_log'].append(err_msg)
            return {"error": err_msg, "step_log": state['step_log']}

    def code_generate_node(state: DataInsightsState):
        logger.info(f"[{state['session_id']}] Generating plot code...")
        question = state['router_decision'].get('contextualized_question', state['question'])
        state['step_log'].append("🐍 Generating Python code for visualization...")
        context = state.get('query_result') or state['data_context']
        code = code_gen_agent.generate(question, context)
        return {"plot_code": code, "step_log": state['step_log']}

    def code_execute_node(state: DataInsightsState):
        logger.info(f"[{state['session_id']}] Executing plot code...")
        state['step_log'].append("🚀 Executing Python code to generate plot...")
        result = code_executor_service.run_plot_code(state['plot_code'])
        if result['error']:
            err_msg = f"❌ Plotting Failed: {result['error']}"
            state['step_log'].append(err_msg)
            return {"error": err_msg, "step_log": state['step_log']}
        return {"plot_path": result['plot_path'], "step_log": state['step_log']}

    def insights_node(state: DataInsightsState):
        logger.info(f"[{state['session_id']}] Generating final insight...")
        state['step_log'].append("💡 Generating final insight...")
        question = state['router_decision'].get('contextualized_question', state['question'])
        context = state.get('query_result') or state['summary']
        plot_info = f"A plot is available at: {state['plot_path']}" if state.get('plot_path') else ""
        insight = insights_agent.generate(question, context, plot_info, state['data_context'])
        return {"final_insight": insight, "step_log": state['step_log']}

    def should_proceed(state: DataInsightsState):
        if state.get("error"):
            return END
        if state['router_decision'].get('requires_sql'):
            return 'sql_generate'
        if state['router_decision'].get('requires_plot'):
            return 'code_generate'
        return 'generate_insight'

    def after_sql(state: DataInsightsState):
        if state.get("error"):
            return END
        if state['router_decision'].get('requires_plot'):
            return 'code_generate'
        return 'generate_insight'

    workflow = StateGraph(DataInsightsState)
    workflow.add_node("route", route_node)
    workflow.add_node("sql_generate", sql_generate_node)
    workflow.add_node("sql_execute", sql_execute_node)
    workflow.add_node("code_generate", code_generate_node)
    workflow.add_node("code_execute", code_execute_node)
    workflow.add_node("generate_insight", insights_node)
    workflow.set_entry_point("route")
    workflow.add_conditional_edges("route", should_proceed, {
        "sql_generate": "sql_generate",
        "code_generate": "code_generate",
        "generate_insight": "generate_insight",
        END: END,
    })
    workflow.add_edge("sql_generate", "sql_execute")
    workflow.add_conditional_edges("sql_execute", after_sql, {
        "code_generate": "code_generate",
        "generate_insight": "generate_insight",
        END: END,
    })
    workflow.add_edge("code_generate", "code_execute")
    workflow.add_edge("code_execute", "generate_insight")
    workflow.add_edge("generate_insight", END)
    return workflow.compile()
