"""
PRISM Predictive Modeling API endpoints.
"""
import zipfile
import logging
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse

from backend.config import settings
from backend.security import verify_api_key
from backend.models.schemas import StartModelingRequest, ExecuteModelingRequest
from backend.dependencies import get_predictive_modeling_graph
from backend.workflows.predictive_modeling import PredictiveModelingState

logger = logging.getLogger("NL2Dash.PRISM")

router = APIRouter(prefix="/api/modeling", tags=["Predictive Modeling"])

@router.get("/download")
async def download_pipeline(path: str = Query(...)):
    """Download the generated modeling pipeline zip."""
    file_path = Path(path)
    
    # Security: Ensure the path is within settings.PROCESSED_DIR
    try:
        if settings.PROCESSED_DIR not in file_path.resolve().parents and file_path.resolve() != settings.PROCESSED_DIR / file_path.name:
            raise HTTPException(status_code=403, detail="Access denied")
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid path")
        
    if not file_path.exists() or not file_path.is_file():
        raise HTTPException(status_code=404, detail="Artifact not found")
        
    return FileResponse(
        path=str(file_path),
        filename=file_path.name,
        media_type='application/zip'
    )


@router.post("/start")
async def start_modeling_pipeline(payload: dict, api_key: str = Depends(verify_api_key)):
    """Start the predictive modeling pipeline using LLM directly against SQLite."""
    try:
        from backend.dependencies import get_orchestrator, get_llm_service
        
        task_desc = payload.get("task_description", "")
        db_id = payload.get("source_data", "")
        target_col = payload.get("target_column", "")
        
        orchestrator = get_orchestrator()
        schema_context = orchestrator._get_schema_context(db_id)
        
        try:
            session_id = payload.get("session_id", "default_session")
            
            # 1. Build local BIRD SQLite source config
            db_path = str(settings.databases_path / db_id / f"{db_id}.sqlite")
            source_config = {"type": "sqlite", "path": db_path}
            
            graph = get_predictive_modeling_graph()
            
            initial_state = PredictiveModelingState(
                session_id=session_id,
                task_description=task_desc,
                source_config=source_config,
                data_context=schema_context,
                step_log=[], dataset_path=db_path,
                data_profile="", ml_plan={}, requirements_txt="",
                readme_md="", generated_code="", execution_log="",
                artifacts={}, error=None, correction_attempts=0,
            )

            # Invoke PRISM Graph
            final_state = graph.invoke(initial_state)

            if final_state.get("error"):
                error_detail = final_state["error"]
                if final_state.get("execution_log"):
                    error_detail += f"\n\nTraceback Execution Log:\n{final_state['execution_log']}"
                raise HTTPException(status_code=500, detail=error_detail)

            code = final_state.get("generated_code", "")
            
            # Zip all artifacts
            zip_path = Path(settings.PROCESSED_DIR) / f"{session_id}_pipeline.zip"
            with zipfile.ZipFile(zip_path, 'w') as zf:
                zf.writestr("pipeline.py", code)
                zf.writestr("requirements.txt", final_state.get("requirements_txt", ""))
                zf.writestr("README.md", final_state.get("readme_md", ""))

            return {
                "code": code,
                "report": final_state.get("readme_md", ""),
                "requirements_txt": final_state.get("requirements_txt", ""),
                "step_log": final_state.get("step_log", []),
                "execution_log": final_state.get("execution_log", ""),
                "download_path": str(zip_path),
            }
        except HTTPException:
            raise
            
    except Exception as e:
        logger.error(f"Error starting modeling pipeline: {e}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(e))
