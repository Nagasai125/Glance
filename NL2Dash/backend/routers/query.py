"""
Query Agent API endpoints: NL question → SQL → results.
"""
import sqlite3
from fastapi import APIRouter, Depends, HTTPException

from backend.config import settings
from backend.security import verify_api_key
from backend.models.schemas import QueryRequest, QueryResponse, ExecuteSQLRequest, SQLExecutionResponse, AgentTrace
from backend.dependencies import get_text2sql_agent

router = APIRouter(prefix="/api/query", tags=["Query Agent"])


@router.post("/", response_model=QueryResponse)
async def generate_sql(request: QueryRequest, api_key: str = Depends(verify_api_key)):
    """Convert a natural language question to SQL and execute it."""
    agent = get_text2sql_agent()
    result = agent.process(
        question=request.question,
        db_id=request.db_id,
        evidence=request.evidence or "",
        difficulty=request.difficulty or "moderate",
    )

    trace = [
        AgentTrace(
            step=t['step'],
            input_data=t.get('input_data'),
            output_data=t.get('output_data'),
            duration_ms=t.get('duration_ms'),
        )
        for t in result.get('agent_trace', [])
    ]

    return QueryResponse(
        success=result['success'],
        sql_query=result.get('sql_query'),
        stage=result.get('stage', 'generation'),
        execution_result=result.get('execution_result'),
        column_names=result.get('column_names'),
        error=result.get('error'),
        agent_trace=trace,
        context=result.get('context', {}),
    )


@router.post("/execute-sql", response_model=SQLExecutionResponse)
async def execute_raw_sql(request: ExecuteSQLRequest, api_key: str = Depends(verify_api_key)):
    """Execute a raw SQL query on a specified database."""
    db_path = settings.databases_path / request.db_id / f"{request.db_id}.sqlite"
    if not db_path.exists():
        raise HTTPException(status_code=404, detail=f"Database '{request.db_id}' not found")

    try:
        with sqlite3.connect(str(db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute(request.sql)
            columns = [desc[0] for desc in cursor.description] if cursor.description else []
            rows = [list(row) for row in cursor.fetchmany(200)]
        return SQLExecutionResponse(
            success=True, result=rows, column_names=columns, row_count=len(rows),
        )
    except Exception as e:
        return SQLExecutionResponse(success=False, error=str(e))
