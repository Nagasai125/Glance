"""
NL2Dash Orchestrator API endpoint.
"""
import logging
from fastapi import APIRouter, Depends, HTTPException

from backend.security import verify_api_key
from backend.models.schemas import OrchestratorRequest, OrchestratorResponse, DashboardLayout, DashboardWidget, AgentTrace
from backend.dependencies import get_orchestrator

logger = logging.getLogger("NL2Dash.Orchestrator")

router = APIRouter(prefix="/api/orchestrate", tags=["Glance Orchestrator"])


@router.post("/", response_model=OrchestratorResponse)
async def orchestrate_query(request: OrchestratorRequest, api_key: str = Depends(verify_api_key)):
    """Convert a natural language query into a fully composed dashboard."""
    try:
        orchestrator = get_orchestrator()
        result = orchestrator.orchestrate(request.query, request.db_id)

        dashboard = None
        if result.get("dashboard"):
            d = result["dashboard"]
            widgets = [
                DashboardWidget(
                    widget_type=w.get("widget_type", "table"),
                    title=w.get("title", ""),
                    data=w.get("data"),
                    config=w.get("config", {}),
                    col_span=w.get("col_span", 1),
                    row_span=w.get("row_span", 1),
                )
                for w in d.get("widgets", [])
            ]
            dashboard = DashboardLayout(
                layout_type=d.get("layout_type", "overview"),
                columns=d.get("columns", 4),
                title=d.get("title", "Dashboard"),
                subtitle=d.get("subtitle"),
                widgets=widgets,
                narrative=d.get("narrative"),
            )

        trace = [
            AgentTrace(
                step=t.get("step", ""),
                output_data=t.get("output_data"),
            )
            for t in result.get("agent_trace", [])
        ]

        return OrchestratorResponse(
            success=result.get("success", False),
            dashboard=dashboard,
            sql_queries=result.get("sql_queries", []),
            insights=result.get("insights"),
            error=result.get("error"),
            html=result.get("html"),
            agent_trace=trace,
        )

    except Exception as e:
        logger.error(f"Orchestration error: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
