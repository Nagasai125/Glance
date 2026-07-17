"""
Schema exploration API endpoints.
"""
import json
import sqlite3
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, HTTPException

from backend.config import settings
from backend.security import verify_api_key
from backend.models.schemas import DatabaseSchema, DatabaseSummary, TableInfo, ColumnInfo, ForeignKey
from backend.dependencies import get_metadata_service, get_schema_linker


router = APIRouter(prefix="/api/schema", tags=["Schema Explorer"])


@router.get("/databases", response_model=List[DatabaseSummary])
async def list_databases(api_key: str = Depends(verify_api_key)):
    """List all available databases with summary statistics."""
    from backend.dependencies import get_dev_tables_data
    dev_tables = get_dev_tables_data()
    metadata_service = get_metadata_service()

    databases = []
    for db_info in dev_tables:
        db_id = db_info['db_id']
        total_cols = sum(1 for tbl_idx, _ in db_info['column_names'] if tbl_idx != -1)
        descriptions = metadata_service.get_descriptions(db_id)
        databases.append(DatabaseSummary(
            db_id=db_id,
            table_count=len(db_info['table_names_original']),
            total_columns=total_cols,
            has_descriptions=bool(descriptions),
        ))
    return databases


@router.get("/databases/{db_id}", response_model=DatabaseSchema)
async def get_database_schema(db_id: str, api_key: str = Depends(verify_api_key)):
    """Get detailed schema for a database including metadata and profiling data."""
    from backend.dependencies import get_dev_tables_data
    dev_tables = get_dev_tables_data()
    metadata_service = get_metadata_service()

    db_info = next((d for d in dev_tables if d['db_id'] == db_id), None)
    if not db_info:
        raise HTTPException(status_code=404, detail=f"Database '{db_id}' not found")

    fused = metadata_service.get_fused_metadata(db_id)
    profile_map = {}
    for t in fused.get('tables', []):
        for c in t.get('columns', []):
            profile_map[f"{t['table_name']}.{c['column_name']}"] = c

    tables = []
    for i, table_name_alias in enumerate(db_info['table_names']):
        original_table_name = db_info['table_names_original'][i]
        columns = []
        for j, (tbl_idx, col_name_alias) in enumerate(db_info['column_names']):
            if tbl_idx == i:
                original_col_name = db_info['column_names_original'][j][1]
                col_type = db_info['column_types'][j]
                profile = profile_map.get(f"{original_table_name}.{original_col_name}", {})
                columns.append(ColumnInfo(
                    name=col_name_alias,
                    original_name=original_col_name,
                    type=col_type,
                    description=profile.get("description") or None,
                    value_description=profile.get("value_description") or None,
                    total_rows=profile.get("total_rows"),
                    distinct_count=profile.get("distinct_count"),
                    sample_values=profile.get("sample_values"),
                ))
        row_count = None
        if columns and columns[0].total_rows is not None:
            row_count = columns[0].total_rows

        tables.append(TableInfo(
            name=table_name_alias,
            original_name=original_table_name,
            columns=columns,
            row_count=row_count,
        ))

    foreign_keys = []
    for fk in db_info.get('foreign_keys', []):
        if not isinstance(fk, (list, tuple)) or len(fk) != 2:
            continue
        col_idx_from, col_idx_to = fk
        if not all(isinstance(idx, int) and idx < len(db_info['column_names']) for idx in [col_idx_from, col_idx_to]):
            continue
        tbl_from = db_info['table_names'][db_info['column_names'][col_idx_from][0]]
        col_from = db_info['column_names'][col_idx_from][1]
        tbl_to = db_info['table_names'][db_info['column_names'][col_idx_to][0]]
        col_to = db_info['column_names'][col_idx_to][1]
        foreign_keys.append(ForeignKey(
            from_table=tbl_from, from_column=col_from,
            to_table=tbl_to, to_column=col_to,
        ))

    return DatabaseSchema(
        db_id=db_id,
        tables=tables,
        foreign_keys=foreign_keys,
    )


@router.get("/databases/{db_id}/sample-data/{table_name}")
async def get_sample_data(db_id: str, table_name: str, limit: int = 20, api_key: str = Depends(verify_api_key)):
    """Get sample rows from a specific table."""
    db_path = settings.databases_path / db_id / f"{db_id}.sqlite"
    if not db_path.exists():
        raise HTTPException(status_code=404, detail=f"Database file not found for '{db_id}'")

    try:
        with sqlite3.connect(str(db_path)) as conn:
            cursor = conn.cursor()
            cursor.execute(f'SELECT * FROM "{table_name}" LIMIT {limit}')
            columns = [desc[0] for desc in cursor.description]
            rows = [list(row) for row in cursor.fetchall()]
        return {"columns": columns, "rows": rows, "table": table_name, "db_id": db_id}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))
