"""
Evaluation API endpoints: async background runs with progress, pause/resume, and cancellation.

Key design decisions:
- Each sample runs inside a ThreadPoolExecutor with a hard 5-minute timeout.
- Cancellation sets a flag and unblocks all waits — the worker exits cleanly.
- The executor always uses shutdown(wait=False) to prevent blocking.
"""
import json
import time
import uuid
import logging
import threading
import concurrent.futures
from typing import List, Optional
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse

from backend.config import settings
from backend.security import verify_api_key
from backend.models.schemas import EvaluationRequest
from backend.dependencies import get_text2sql_agent, get_evaluation_service

logger = logging.getLogger("Text2SQL")

router = APIRouter(prefix="/api/evaluate", tags=["Evaluation"])

# ── Global evaluation state ─────────────────────────────────────────────────
_eval_state = {
    "status": "idle",
    "run_id": None,
    "progress": 0,
    "total_samples": 0,
    "current_sample": 0,
    "current_question": "",
    "current_db": "",
    "current_step": "",
    "current_step_num": 0,
    "provider": "",
    "model_name": "",
    "start_time": None,
    "elapsed_seconds": 0,
    "result": None,
    "error": None,
    "last_error": None,
    "cancel_requested": False,
    "pause_requested": False,
    "audit_log": [],
}
_eval_lock = threading.Lock()
_eval_thread: Optional[threading.Thread] = None
_pause_event = threading.Event()
_pause_event.set()  # Start unpaused

MAX_SAMPLE_SECONDS = 300  # 5 minutes per sample


def _emit_log(level: str, message: str, sample: int = None, db: str = None, step: str = None):
    entry = {
        "ts": round(time.time(), 3),
        "level": level,
        "message": message,
        "sample": sample,
        "db": db,
        "step": step,
    }
    _eval_state["audit_log"].append(entry)
    if len(_eval_state["audit_log"]) > 2000:
        _eval_state["audit_log"] = _eval_state["audit_log"][-2000:]


def _reset_state():
    _eval_state.update({
        "status": "idle",
        "run_id": None,
        "progress": 0,
        "total_samples": 0,
        "current_sample": 0,
        "current_question": "",
        "current_db": "",
        "current_step": "",
        "current_step_num": 0,
        "provider": "",
        "model_name": "",
        "start_time": None,
        "elapsed_seconds": 0,
        "result": None,
        "error": None,
        "last_error": None,
        "cancel_requested": False,
        "pause_requested": False,
        "audit_log": [],
    })
    _pause_event.set()


def _get_dataset_for_run(all_data, run_full, samples_per_difficulty, db_ids=None):
    if db_ids:
        all_data = [d for d in all_data if d['db_id'] in db_ids]
    if run_full:
        return all_data
    df = pd.DataFrame(all_data)
    df['difficulty'] = df['difficulty'].replace('hard', 'challenging')
    sampled = []
    for db_id in df['db_id'].unique():
        for diff in ['simple', 'moderate', 'challenging']:
            subset = df[(df['db_id'] == db_id) & (df['difficulty'] == diff)]
            n = min(samples_per_difficulty, len(subset))
            if n > 0:
                sampled.append(subset.sample(n=n, random_state=42))
    return pd.concat(sampled).to_dict(orient='records') if sampled else []


def _parse_llm_error(error_str: str) -> str:
    e = str(error_str).lower()
    if "429" in e or "quota" in e or "rate_limit" in e:
        return "API quota exceeded. Please check your plan and billing, or switch provider."
    elif "401" in e or "invalid_api_key" in e or "authentication" in e:
        return "Invalid API key. Update your API key in Settings."
    elif "futures unfinished" in e or ("futures" in e and "unfinished" in e):
        return "LLM response timed out (candidates did not complete in time)."
    elif "timed out" in e or "timeout" in e:
        return "Request timed out. The LLM provider may be experiencing high load."
    elif "503" in e or "overloaded" in e:
        return "LLM service temporarily overloaded. Try again shortly."
    elif "context_length" in e or "too long" in e:
        return "Prompt too long for the model's context window."
    return f"LLM Error: {error_str[:200]}"


def _is_cancelled() -> bool:
    return _eval_state.get("cancel_requested", False)


def _process_single_sample(agent, sample, idx, total):
    """
    Run agent.process() for a single sample.
    Returns the result dict. Called from inside a ThreadPoolExecutor.
    """
    return agent.process(
        question=sample['question'],
        db_id=sample['db_id'],
        evidence=sample.get('evidence', ''),
        difficulty=sample.get('difficulty', 'moderate'),
        sample_id=sample.get('question_id', idx),
        is_cancelled=_is_cancelled,
        on_step=lambda num, name: (
            _eval_state.update({"current_step": name, "current_step_num": num}),
            _emit_log("INFO", f"Pipeline step {num}/9: {name}",
                       sample=idx + 1,
                       db=sample['db_id'],
                       step=name)
        ),
    )


def _run_evaluation_worker(request: EvaluationRequest):
    """Background worker thread for the full evaluation loop."""
    run_id = str(uuid.uuid4())[:8]

    with _eval_lock:
        _eval_state["run_id"] = run_id
        _eval_state["status"] = "running"
        _eval_state["start_time"] = time.time()

    try:
        with open(settings.dev_data_path, 'r', encoding='utf-8') as f:
            full_data = json.load(f)

        dataset = _get_dataset_for_run(
            full_data, request.run_full,
            request.samples_per_difficulty, request.db_ids,
        )
        if not dataset:
            with _eval_lock:
                _eval_state["status"] = "failed"
                _eval_state["error"] = "No samples matched the criteria"
            return

        with _eval_lock:
            _eval_state["total_samples"] = len(dataset)

        agent = get_text2sql_agent()
        eval_service = get_evaluation_service()

        _eval_state["provider"] = settings.MODEL_PROVIDER
        _eval_state["model_name"] = settings.MODEL_NAME
        _emit_log("INFO",
                   f"Evaluation started: {len(dataset)} samples, "
                   f"agent={settings.MODEL_PROVIDER}/{settings.MODEL_NAME}")

        all_results = []
        gt_queries, db_paths, difficulties, questions, evidences = [], [], [], [], []

        for i, sample in enumerate(dataset):
            # ── Cancel check ────────────────────────────────────────────
            if _is_cancelled():
                with _eval_lock:
                    _eval_state["status"] = "cancelled"
                    _eval_state["elapsed_seconds"] = time.time() - _eval_state["start_time"]
                _emit_log("WARN", f"Cancelled by user at sample {i+1}/{len(dataset)}")
                return

            # ── Pause gate ──────────────────────────────────────────────
            if _eval_state["pause_requested"]:
                with _eval_lock:
                    _eval_state["status"] = "paused"
                _emit_log("WARN", f"Paused at sample {i+1}", sample=i+1)
            _pause_event.wait()
            if _is_cancelled():
                with _eval_lock:
                    _eval_state["status"] = "cancelled"
                    _eval_state["elapsed_seconds"] = time.time() - _eval_state["start_time"]
                _emit_log("WARN", f"Cancelled during pause at sample {i+1}")
                return
            with _eval_lock:
                if _eval_state["status"] == "paused":
                    _eval_state["status"] = "running"
                    _emit_log("INFO", "Evaluation resumed")

            # ── Update progress ─────────────────────────────────────────
            with _eval_lock:
                _eval_state["current_sample"] = i + 1
                _eval_state["progress"] = int(i / len(dataset) * 100)
                _eval_state["current_question"] = sample['question'][:120]
                _eval_state["current_db"] = sample['db_id']
                _eval_state["elapsed_seconds"] = time.time() - _eval_state["start_time"]
            _emit_log("INFO",
                       f"Processing {i+1}/{len(dataset)}: {sample['question'][:80]}",
                       sample=i+1, db=sample['db_id'])

            # ── Run sample with hard timeout ────────────────────────────
            result = None
            executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
            try:
                future = executor.submit(_process_single_sample, agent, sample, i, len(dataset))
                result = future.result(timeout=MAX_SAMPLE_SECONDS)
            except concurrent.futures.TimeoutError:
                msg = f"Sample {i+1} timed out after {MAX_SAMPLE_SECONDS}s — skipped"
                logger.warning(msg)
                _emit_log("WARN", msg, sample=i+1, db=sample['db_id'])
                with _eval_lock:
                    _eval_state["last_error"] = {
                        "sample": i + 1,
                        "question": sample['question'][:100],
                        "db_id": sample['db_id'],
                        "message": f"Timed out after {MAX_SAMPLE_SECONDS}s",
                        "raw_error": "TimeoutError",
                        "timestamp": time.time(),
                    }
                result = {"generated_sql": "", "error": f"Timed out after {MAX_SAMPLE_SECONDS}s"}
            except Exception as exc:
                msg = _parse_llm_error(str(exc))
                _emit_log("ERROR", f"Sample {i+1} error: {msg}", sample=i+1, db=sample['db_id'])
                with _eval_lock:
                    _eval_state["last_error"] = {
                        "sample": i + 1,
                        "question": sample['question'][:100],
                        "db_id": sample['db_id'],
                        "message": msg,
                        "raw_error": str(exc),
                        "timestamp": time.time(),
                    }
                result = {"generated_sql": "", "error": str(exc)}
            finally:
                # NEVER block on executor shutdown
                try:
                    executor.shutdown(wait=False, cancel_futures=True)
                except TypeError:
                    executor.shutdown(wait=False)

            # ── Post-sample cancel check ────────────────────────────────
            if _is_cancelled():
                with _eval_lock:
                    _eval_state["status"] = "cancelled"
                    _eval_state["elapsed_seconds"] = time.time() - _eval_state["start_time"]
                _emit_log("WARN", f"Cancelled after sample {i+1}")
                return

            # Also check if agent returned a cancel result
            if result and "cancelled by user" in str(result.get("error", "")).lower():
                with _eval_lock:
                    _eval_state["status"] = "cancelled"
                    _eval_state["elapsed_seconds"] = time.time() - _eval_state["start_time"]
                _emit_log("WARN", f"Cancelled (agent detected) at sample {i+1}")
                return

            # ── Handle failures ─────────────────────────────────────────
            if result and not result.get('generated_sql'):
                raw_err = str(result.get('error', ''))
                error_msg = _parse_llm_error(raw_err)
                if "timed out" not in raw_err.lower():
                    _emit_log("ERROR", f"Sample {i+1} failed: {error_msg}",
                              sample=i+1, db=sample['db_id'])

                # Auto-pause on critical errors (auth / quota)
                raw_lower = raw_err.lower()
                if any(k in raw_lower for k in ['429', 'quota', '401', 'invalid_api_key', 'authentication']):
                    with _eval_lock:
                        _eval_state["last_error"] = {
                            "sample": i + 1,
                            "question": sample['question'][:100],
                            "db_id": sample['db_id'],
                            "message": error_msg,
                            "raw_error": raw_err,
                            "timestamp": time.time(),
                        }
                        _eval_state["pause_requested"] = True
                        _eval_state["status"] = "paused"
                        _pause_event.clear()
                    logger.warning(f"Auto-paused: {error_msg}")
                    _pause_event.wait()
                    if _is_cancelled():
                        with _eval_lock:
                            _eval_state["status"] = "cancelled"
                        return
                    with _eval_lock:
                        _eval_state["status"] = "running"

            # ── Accumulate results ──────────────────────────────────────
            if result is None:
                result = {"generated_sql": "", "error": "Unknown error"}
            all_results.append(result)
            if result.get('generated_sql'):
                _emit_log("SUCCESS", f"Sample {i+1} completed",
                          sample=i+1, db=sample['db_id'])
            gt_queries.append(sample['SQL'])
            db_paths.append(str(
                settings.databases_path / sample['db_id'] / f"{sample['db_id']}.sqlite"
            ))
            difficulties.append(sample['difficulty'])
            questions.append(sample['question'])
            evidences.append(sample.get('evidence', ''))

        # ── Final cancel check before scoring ───────────────────────────
        if _is_cancelled():
            with _eval_lock:
                _eval_state["status"] = "cancelled"
                _eval_state["elapsed_seconds"] = time.time() - _eval_state["start_time"]
            return

        eval_result = eval_service.evaluate(
            all_results, gt_queries, db_paths, difficulties,
            questions=questions, evidences=evidences,
            provider=settings.MODEL_PROVIDER, model_name=settings.MODEL_NAME,
        )

        with _eval_lock:
            _eval_state["status"] = "completed"
            _eval_state["progress"] = 100
            _eval_state["result"] = eval_result
            _eval_state["elapsed_seconds"] = time.time() - _eval_state["start_time"]
        _emit_log("SUCCESS",
                   f"Evaluation complete. EX: {eval_result.get('ex_scores', {}).get('all', 0):.1f}%")

    except Exception as e:
        _emit_log("ERROR", f"Evaluation run failed: {str(e)[:200]}")
        logger.error(f"Evaluation failed: {e}", exc_info=True)
        with _eval_lock:
            _eval_state["status"] = "failed"
            _eval_state["error"] = str(e)
            _eval_state["last_error"] = {
                "sample": _eval_state.get("current_sample", 0),
                "message": _parse_llm_error(str(e)),
                "raw_error": str(e),
                "timestamp": time.time(),
            }
            if _eval_state["start_time"]:
                _eval_state["elapsed_seconds"] = time.time() - _eval_state["start_time"]


# ── API Routes ──────────────────────────────────────────────────────────────

@router.post("/start")
async def start_evaluation(request: EvaluationRequest, api_key: str = Depends(verify_api_key)):
    global _eval_thread
    if _eval_state["status"] in ("running", "paused", "pausing"):
        raise HTTPException(status_code=409, detail="Evaluation already running")
    _reset_state()
    _eval_thread = threading.Thread(target=_run_evaluation_worker, args=(request,), daemon=True)
    _eval_thread.start()
    return {"message": "Evaluation started", "status": "running"}


@router.post("/reset")
async def reset_evaluation(api_key: str = Depends(verify_api_key)):
    """Reset evaluation state to idle. Called by 'New Evaluation' button."""
    if _eval_state["status"] in ("running", "paused", "pausing"):
        raise HTTPException(status_code=409, detail="Cannot reset while evaluation is running")
    _reset_state()
    return {"message": "Evaluation state reset", "status": "idle"}


@router.post("/pause")
async def pause_evaluation(api_key: str = Depends(verify_api_key)):
    if _eval_state["status"] not in ("running", "pausing"):
        raise HTTPException(status_code=400, detail="Evaluation is not running")
    with _eval_lock:
        _eval_state["pause_requested"] = True
        if _eval_state["status"] == "running":
            _eval_state["status"] = "pausing"
    _pause_event.clear()
    return {"message": "Pause requested", "status": "pausing"}


@router.post("/resume")
async def resume_evaluation(api_key: str = Depends(verify_api_key)):
    if _eval_state["status"] not in ("paused", "pausing"):
        raise HTTPException(status_code=400, detail="Evaluation is not paused")
    with _eval_lock:
        _eval_state["pause_requested"] = False
        _eval_state["last_error"] = None
        _eval_state["status"] = "running"
    _pause_event.set()
    return {"message": "Evaluation resumed", "status": "running"}


@router.post("/cancel")
async def cancel_evaluation(api_key: str = Depends(verify_api_key)):
    if _eval_state["status"] not in ("running", "paused", "pausing", "cancelling"):
        raise HTTPException(status_code=400, detail="No evaluation is currently running")
    with _eval_lock:
        _eval_state["cancel_requested"] = True
        _eval_state["status"] = "cancelling"
    _pause_event.set()  # Unblock if paused
    return {"message": "Cancel requested", "status": "cancelling"}


@router.post("/clear-error")
async def clear_error(api_key: str = Depends(verify_api_key)):
    with _eval_lock:
        _eval_state["last_error"] = None
    return {"message": "Error cleared"}


@router.get("/progress")
async def get_progress(api_key: str = Depends(verify_api_key)):
    elapsed = _eval_state.get("elapsed_seconds", 0)
    if _eval_state["status"] in ("running", "pausing", "cancelling") and _eval_state["start_time"]:
        elapsed = round(time.time() - _eval_state["start_time"], 1)
    return JSONResponse(
        content={
            "status": _eval_state["status"],
            "run_id": _eval_state["run_id"],
            "progress": _eval_state["progress"],
            "total_samples": _eval_state["total_samples"],
            "current_sample": _eval_state["current_sample"],
            "current_question": _eval_state["current_question"],
            "current_db": _eval_state["current_db"],
            "current_step": _eval_state.get("current_step", ""),
            "current_step_num": _eval_state.get("current_step_num", 0),
            "provider": _eval_state.get("provider", ""),
            "model_name": _eval_state.get("model_name", ""),
            "elapsed_seconds": elapsed,
            "error": _eval_state["error"],
            "last_error": _eval_state["last_error"],
            "has_result": _eval_state["result"] is not None,
        },
        headers={
            "Cache-Control": "no-store, no-cache, must-revalidate",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


@router.get("/latest-result")
async def get_latest_result(api_key: str = Depends(verify_api_key)):
    if not _eval_state["result"]:
        raise HTTPException(status_code=404, detail="No completed evaluation result")
    return _eval_state["result"]


@router.post("/sync")
async def run_evaluation_sync(request: EvaluationRequest, api_key: str = Depends(verify_api_key)):
    with open(settings.dev_data_path, 'r', encoding='utf-8') as f:
        full_data = json.load(f)
    dataset = _get_dataset_for_run(full_data, request.run_full, request.samples_per_difficulty, request.db_ids)
    if not dataset:
        raise HTTPException(status_code=400, detail="No samples matched")
    agent = get_text2sql_agent()
    eval_service = get_evaluation_service()
    all_results, gt_queries, db_paths, difficulties, questions, evidences = [], [], [], [], [], []
    for i, sample in enumerate(dataset):
        result = agent.process(
            question=sample['question'], db_id=sample['db_id'],
            evidence=sample.get('evidence', ''), difficulty=sample.get('difficulty', 'moderate'),
            sample_id=sample.get('question_id', i),
        )
        all_results.append(result)
        gt_queries.append(sample['SQL'])
        db_paths.append(str(settings.databases_path / sample['db_id'] / f"{sample['db_id']}.sqlite"))
        difficulties.append(sample['difficulty'])
        questions.append(sample['question'])
        evidences.append(sample.get('evidence', ''))
    return eval_service.evaluate(
        all_results, gt_queries, db_paths, difficulties,
        questions=questions, evidences=evidences,
        provider=settings.MODEL_PROVIDER, model_name=settings.MODEL_NAME,
    )


@router.get("/results")
async def get_all_results(api_key: str = Depends(verify_api_key)):
    eval_service = get_evaluation_service()
    return eval_service.get_all_runs()


@router.get("/results/{run_id}")
async def get_result(run_id: str, api_key: str = Depends(verify_api_key)):
    eval_service = get_evaluation_service()
    result = eval_service.get_run(run_id)
    if not result:
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return result


@router.delete("/history")
async def clear_evaluation_history(api_key: str = Depends(verify_api_key)):
    eval_service = get_evaluation_service()
    eval_service.clear_history()
    return {"message": "Evaluation history cleared"}


@router.delete("/results/{run_id}")
async def delete_run(run_id: str, api_key: str = Depends(verify_api_key)):
    eval_service = get_evaluation_service()
    if not eval_service.delete_run(run_id):
        raise HTTPException(status_code=404, detail=f"Run '{run_id}' not found")
    return {"message": f"Run '{run_id}' deleted"}


@router.get("/audit")
async def get_audit_log(api_key: str = Depends(verify_api_key), since_index: int = 0):
    log = _eval_state.get("audit_log", [])
    return {
        "run_id": _eval_state.get("run_id"),
        "status": _eval_state.get("status"),
        "total": len(log),
        "entries": log[since_index:],
    }
