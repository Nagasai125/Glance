"""
Candidate ranker: execution-agreement ranking (majority vote on result sets).
"""
import sqlite3
import hashlib
import json
import time
import logging
from typing import List, Dict, Any
from collections import Counter

logger = logging.getLogger("Text2SQL")


class CandidateRanker:
    @staticmethod
    def rank_candidates(candidates: List[str], db_path: str, limit: int = 100) -> Dict[str, Any]:
        if not candidates:
            return {"best_sql": "", "best_result": None, "ranking_method": "empty"}
        if len(candidates) == 1:
            result = CandidateRanker._execute(candidates[0], db_path, limit)
            return {"best_sql": candidates[0], "best_result": result, "all_candidates": [{"sql": candidates[0], "result": result, "rank": 1}], "ranking_method": "single", "agreement_groups": 1}
        executed = []
        for i, sql in enumerate(candidates):
            result = CandidateRanker._execute(sql, db_path, limit)
            result_hash = CandidateRanker._hash_result(result) if result["success"] else f"error_{i}"
            executed.append({"sql": sql, "result": result, "result_hash": result_hash, "index": i})
        successful = [e for e in executed if e["result"]["success"]]
        if not successful:
            return {"best_sql": candidates[0], "best_result": executed[0]["result"], "all_candidates": [{"sql": e["sql"], "success": e["result"]["success"], "rank": i+1} for i, e in enumerate(executed)], "ranking_method": "all_failed", "agreement_groups": 0}
        hash_counts = Counter(e["result_hash"] for e in successful)
        best_hash = hash_counts.most_common(1)[0][0]
        majority_group = [e for e in successful if e["result_hash"] == best_hash]
        majority_group.sort(key=lambda e: e["result"].get("duration_ms", float('inf')))
        best = majority_group[0]
        all_candidates = []
        rank = 1
        for e in majority_group:
            all_candidates.append({"sql": e["sql"], "success": True, "rank": rank, "group_size": len(majority_group), "duration_ms": e["result"].get("duration_ms", 0)})
            rank += 1
        for e in successful:
            if e["result_hash"] != best_hash:
                all_candidates.append({"sql": e["sql"], "success": True, "rank": rank, "group_size": hash_counts[e["result_hash"]], "duration_ms": e["result"].get("duration_ms", 0)})
                rank += 1
        for e in executed:
            if not e["result"]["success"]:
                all_candidates.append({"sql": e["sql"], "success": False, "rank": rank, "error": e["result"].get("error", "")})
                rank += 1
        return {"best_sql": best["sql"], "best_result": best["result"], "all_candidates": all_candidates, "ranking_method": "execution_agreement", "agreement_groups": len(hash_counts), "majority_size": len(majority_group), "total_candidates": len(candidates), "successful_candidates": len(successful)}

    @staticmethod
    def _execute(sql: str, db_path: str, limit: int = 100) -> Dict[str, Any]:
        t0 = time.time()
        try:
            with sqlite3.connect(db_path, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute(sql)
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                rows = cursor.fetchmany(limit)
                rows = [list(row) for row in rows]
            return {"success": True, "rows": rows, "columns": columns, "row_count": len(rows), "duration_ms": round((time.time() - t0) * 1000, 2)}
        except Exception as e:
            return {"success": False, "error": str(e), "duration_ms": round((time.time() - t0) * 1000, 2)}

    @staticmethod
    def _hash_result(result: Dict[str, Any]) -> str:
        if not result.get("success"):
            return "error"
        rows = result.get("rows", [])
        cols = result.get("columns", [])
        try:
            canonical = json.dumps({"columns": cols, "rows": sorted([json.dumps(r, default=str) for r in rows])}, sort_keys=True)
            return hashlib.md5(canonical.encode()).hexdigest()
        except Exception:
            return hashlib.md5(json.dumps(rows, default=str).encode()).hexdigest()
