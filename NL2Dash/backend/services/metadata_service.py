"""
Metadata extraction service: DatabaseProfiler and MetadataLoader.
"""
import json
import io
import os
import sqlite3
import logging
from pathlib import Path
from typing import Dict, Any, List

import pandas as pd

logger = logging.getLogger("Text2SQL")


class DatabaseProfiler:
    def __init__(self, cache_path: Path):
        self.cache_path = cache_path
        self.cache_path.mkdir(exist_ok=True)

    def profile_database(self, db_path: str, db_id: str) -> Dict[str, Any]:
        cache_file = self.cache_path / f"{db_id}_profile.json"
        if cache_file.exists():
            with open(cache_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        if not os.path.exists(db_path):
            logger.warning(f"Database not found: {db_path}")
            return {}
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        profile = {"db_id": db_id, "tables": []}
        for table_name in tables:
            table_profile = {"table_name": table_name, "columns": []}
            try:
                cursor.execute(f'PRAGMA table_info("{table_name}");')
                columns_info = cursor.fetchall()
                for col_info in columns_info:
                    col_name, col_type = col_info[1], col_info[2]
                    cursor.execute(f'SELECT COUNT(*) FROM "{table_name}"')
                    total_rows = cursor.fetchone()[0]
                    cursor.execute(f'SELECT COUNT(DISTINCT "{col_name}") FROM "{table_name}"')
                    distinct_count = cursor.fetchone()[0]
                    cursor.execute(f'SELECT "{col_name}" FROM "{table_name}" WHERE "{col_name}" IS NOT NULL LIMIT 5')
                    sample_values = [str(row[0]) for row in cursor.fetchall()]
                    min_val, max_val, null_count = None, None, 0
                    try:
                        cursor.execute(f'SELECT COUNT(*) FROM "{table_name}" WHERE "{col_name}" IS NULL')
                        null_count = cursor.fetchone()[0]
                        if col_type.upper() in ('INTEGER', 'REAL', 'NUMERIC', 'FLOAT', 'INT'):
                            cursor.execute(f'SELECT MIN("{col_name}"), MAX("{col_name}") FROM "{table_name}"')
                            row = cursor.fetchone()
                            min_val, max_val = row[0], row[1]
                    except Exception:
                        pass
                    table_profile["columns"].append({
                        "column_name": col_name, "column_type": col_type,
                        "total_rows": total_rows, "distinct_count": distinct_count,
                        "null_count": null_count, "sample_values": sample_values,
                        "min_value": str(min_val) if min_val is not None else None,
                        "max_value": str(max_val) if max_val is not None else None,
                    })
            except Exception as e:
                logger.warning(f"Could not profile table '{table_name}' in {db_id}: {e}")
            profile["tables"].append(table_profile)
        conn.close()
        with open(cache_file, 'w', encoding='utf-8') as f:
            json.dump(profile, f, indent=2)
        return profile


class MetadataLoader:
    def __init__(self, databases_path: Path):
        self.databases_path = databases_path
        self.cache: Dict[str, Dict] = {}

    def get_human_descriptions(self, db_id: str) -> Dict[str, Dict]:
        if db_id in self.cache:
            return self.cache[db_id]
        metadata_dir = self.databases_path / db_id / "database_description"
        descriptions = {}
        if not metadata_dir.is_dir():
            return descriptions
        csv_files = list(metadata_dir.glob("*.csv"))
        for csv_path in csv_files:
            try:
                try:
                    with open(csv_path, 'r', encoding='utf-8') as f:
                        content = f.read()
                except UnicodeDecodeError:
                    with open(csv_path, 'r', encoding='latin-1') as f:
                        content = f.read()
                df = pd.read_csv(io.StringIO(content))
                df = df.fillna('')
                original_table_name = csv_path.stem
                for _, row in df.iterrows():
                    original_col_name = row.get('original_column_name', '')
                    if not original_col_name:
                        continue
                    key = f"{original_table_name}.{original_col_name}"
                    descriptions[key] = {
                        "description": str(row.get('column_description', '')),
                        "value_description": str(row.get('value_description', '')),
                    }
            except Exception as e:
                logger.error(f"Error parsing metadata '{csv_path}': {e}")
        self.cache[db_id] = descriptions
        return descriptions


class MetadataService:
    def __init__(self, databases_path: Path, cache_path: Path):
        self.databases_path = databases_path
        self.profiler = DatabaseProfiler(cache_path)
        self.metadata_loader = MetadataLoader(databases_path)

    def get_profile(self, db_id: str) -> Dict[str, Any]:
        db_path = str(self.databases_path / db_id / f"{db_id}.sqlite")
        return self.profiler.profile_database(db_path, db_id)

    def get_descriptions(self, db_id: str) -> Dict[str, Dict]:
        return self.metadata_loader.get_human_descriptions(db_id)

    def get_fused_metadata(self, db_id: str) -> Dict[str, Any]:
        profile = self.get_profile(db_id)
        descriptions = self.get_descriptions(db_id)
        for table in profile.get("tables", []):
            table_name = table["table_name"]
            for col in table.get("columns", []):
                col_name = col["column_name"]
                key = f"{table_name}.{col_name}"
                desc_obj = descriptions.get(key, {})
                col["description"] = desc_obj.get("description", "")
                col["value_description"] = desc_obj.get("value_description", "")
        return profile
