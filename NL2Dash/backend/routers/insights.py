"""
PRISM Insights API endpoints.
"""
import json
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Query
from fastapi.responses import FileResponse

from backend.config import settings
from backend.security import verify_api_key
from backend.models.schemas import ProcessSourceRequest, InsightsRequest, ExportReportRequest
from backend.dependencies import (
    get_summarizer_agent, get_excel_loader_service, get_md_converter_service,
    get_report_generator_agent, get_data_insights_graph,
)
from backend.services.prism_agents import DBHandlerService
from backend.workflows.data_insights import DataInsightsState

logger = logging.getLogger("NL2Dash.PRISM")

router = APIRouter(prefix="/api/insights", tags=["Data Insights"])


@router.post("/upload_file")
async def upload_file_endpoint(session_id: str = Form(...), file: UploadFile = File(...)):
    """Accept a file from the browser and save it under data/incoming/."""
    try:
        incoming_dir = Path(settings.DATA_DIR) / "incoming"
        incoming_dir.mkdir(parents=True, exist_ok=True)
        safe_name = file.filename or "uploaded_file"
        save_path = incoming_dir / f"{session_id}_{safe_name}"
        with open(save_path, "wb") as f:
            f.write(await file.read())
        return {"path": str(save_path)}
    except Exception as e:
        logger.error(f"Upload failed: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail="Failed to upload file")


@router.post("/process_source")
async def process_source(request: ProcessSourceRequest, api_key: str = Depends(verify_api_key)):
    """Process a data source (Excel file or database) and return context + summary."""
    try:
        config = request.source_config
        source_type = config.get("type")
        context = ""
        if source_type == "file":
            excel_loader = get_excel_loader_service()
            md_converter = get_md_converter_service()
            sheets = excel_loader.get_sheets(config["path"])
            context = md_converter.convert(config["path"], sheets)
        elif source_type in ["mysql", "postgresql", "sqlite"]:
            db_handler = DBHandlerService(config)
            context = db_handler.get_schema_as_str()
        else:
            raise HTTPException(status_code=400, detail="Invalid source type")
        summarizer = get_summarizer_agent()
        summary = summarizer.summarize(context)
        return {"summary": summary, "data_context": context}
    except Exception as e:
        logger.error(f"Error processing source: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/invoke")
async def invoke_insights_workflow(request: dict, api_key: str = Depends(verify_api_key)):
    """Run the data insights logic against a BIRD SQLite DB directly."""
    try:
        from backend.dependencies import get_orchestrator, get_data_insights_graph
        graph = get_data_insights_graph()
        
        query = request.get("query", "")
        db_id = request.get("context_source", "")
        history = request.get("history", [])
        
        # 1. Get Schema Context natively
        orchestrator = get_orchestrator()
        schema_context = orchestrator._get_schema_context(db_id)
        
        # 2. Build BIRD SQLite source config
        db_path = str(settings.databases_path / db_id / f"{db_id}.sqlite")
        source_config = {"type": "sqlite", "path": db_path}
        
        # 3. Format history string 
        history_str = "\n".join([f"{msg['role']}: {msg['content']}" for msg in history[:-1]])
        
        # 4. Invoke Advanced PRISM Data Insights Graph
        initial_state = DataInsightsState(
            session_id=request.get("session_id", "default_session"),
            question=query,
            history=history_str,
            data_source_config=source_config,
            data_context=schema_context,
            summary=f"BIRD-Bench Database '{db_id}'",
            router_decision={}, sql_query=None, query_result=None,
            plot_code=None, plot_path=None, final_insight="",
            error=None, step_log=[],
        )
        final_state = graph.invoke(initial_state)
        
        if final_state.get("error"):
            raise HTTPException(status_code=500, detail=final_state["error"])
            
        return {
            "response": final_state.get("final_insight", "No insight generated."),
            "plot_path": final_state.get("plot_path"),
            "error": final_state.get("error"),
            "step_log": final_state.get("step_log", []),
        }

    except Exception as e:
        logger.error(f"Error in insights workflow: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))


@router.post("/export_report")
async def export_insights_report(request: ExportReportRequest, api_key: str = Depends(verify_api_key)):
    """Generate a report from chat history."""
    try:
        report_agent = get_report_generator_agent()
        history_str = json.dumps(request.chat_history)
        report_md = report_agent.generate(request.source_name, history_str)
        return {"report_markdown": report_md}
    except Exception as e:
        logger.error(f"Error generating report: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/plot")
async def get_insight_plot(path: str = Query(...)):
    """Return the generated plot image."""
    file_path = Path(path)
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="Plot not found")
    return FileResponse(str(file_path), media_type='image/png')

