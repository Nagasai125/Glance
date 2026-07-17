"""
Logs API: view evaluation run history and detailed logs.
"""
from fastapi import APIRouter, Depends, HTTPException

from backend.security import verify_api_key
from backend.dependencies import get_evaluation_service

router = APIRouter(prefix="/api/logs", tags=["Logs"])


@router.get("/runs")
async def list_runs(api_key: str = Depends(verify_api_key)):
    eval_service = get_evaluation_service()
    return eval_service.get_all_runs()


@router.get("/runs/{run_id}")
async def get_run_details(run_id: str, api_key: str = Depends(verify_api_key)):
    eval_service = get_evaluation_service()
    result = eval_service.get_run(run_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return result


@router.get("/runs/{run_id}/sample/{question_id}")
async def get_sample_detail(run_id: str, question_id: int, api_key: str = Depends(verify_api_key)):
    eval_service = get_evaluation_service()
    result = eval_service.get_run(run_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    detailed = result.get("detailed_results", [])
    sample = next((s for s in detailed if s["question_id"] == question_id), None)
    if not sample:
        raise HTTPException(status_code=404, detail=f"Sample {question_id} not found")
    return sample
