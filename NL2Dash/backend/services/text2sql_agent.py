"""
Core Text2SQL agent: 9-step pipeline with full observability tracing.

Pipeline (per paper, excluding Description Generation):
1. Schema Linking (vector search)
2. Focused Schema + FK Expansion
3. Few-Shot Retrieval (difficulty-aware)
4. AST Generation (LLM JSON decomposition)
5. AST Validation + Repair (rule-based, up to 3 iterations)
6. Prompt Assembly (schema + AST + examples)
7. Multi-Candidate SQL Generation (3 candidates, variable temperature)
8. Candidate Ranking (execution agreement / majority vote)
9. Iterative Refinement (up to 3 attempts on failure)
"""
import json
import time
import sqlite3
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional, Tuple, Callable

from backend.services.llm_service import LLMService
from backend.services.schema_linker import SchemaLinker
from backend.services.prompt_manager import PromptManager
from backend.services.ast_service import (
    ASTGenerator, ASTValidator, ASTRepair,
    parse_schema_for_validation, parse_foreign_keys,
)
from backend.services.candidate_ranker import CandidateRanker

logger = logging.getLogger("Text2SQL")

MAX_AST_REPAIR_ITERATIONS = 3
MAX_REFINEMENT_ATTEMPTS = 3
NUM_CANDIDATES = 3


class Text2SQLAgent:
    """
    Text-to-SQL pipeline with:
    - AST-based structured reasoning
    - Multi-candidate generation with execution-agreement ranking
    - Iterative refinement loop with attempt history
    """

    def __init__(self, llm: LLMService, schema_linker: SchemaLinker,
                 prompt_manager: PromptManager, databases_path: Path):
        self.llm = llm
        self.schema_linker = schema_linker
        self.prompt_manager = prompt_manager
        self.databases_path = databases_path
        self.ast_generator = ASTGenerator(llm)
        self.sql_gen_template = PromptManager.load_prompt_template("direct_sql_generation")
        self.refine_template = PromptManager.load_prompt_template("sql_refinement")

    def process(self, question: str, db_id: str, evidence: str = "",
                difficulty: str = "moderate", sample_id: int = 0,
                is_cancelled: Callable[[], bool] = None,
                on_step: Callable[[int, str], None] = None) -> Dict[str, Any]:
        """
        Execute the full Text-to-SQL pipeline.
        Returns a dictionary containing the predicted SQL, execution results, and trace.
        """
        def _step(num: int, name: str):
            if on_step:
                on_step(num, name)

        if is_cancelled and is_cancelled():
            return {"generated_sql": "", "error": "Evaluation cancelled by user"}
        
        trace = []
        full_context = {}
        pipeline_start = time.time()

        try:
            # ── Step 1: Schema Linking ─────────────────────────────────────
            _step(1, "Schema Linking")
            t0 = time.time()
            relevant_items = self.schema_linker.get_relevant_schema_items(question, db_id)
            trace.append({
                "step": "Schema Linking",
                "input_data": {"question": question, "db_id": db_id},
                "output_data": {
                    "relevant_items_count": len(relevant_items),
                    "items": relevant_items[:10],
                },
                "duration_ms": round((time.time() - t0) * 1000, 2),
            })

            # ── Step 2: Focused Schema + FK Expansion ──────────────────────
            _step(2, "Focused Schema Construction")
            t0 = time.time()
            focused_schema, schema_map = self.schema_linker.get_focused_schema_and_map(
                db_id, relevant_items
            )
            trace.append({
                "step": "Focused Schema Construction",
                "input_data": {
                    "relevant_tables_count": len(
                        set(i.get("table", i.get("name", "")) for i in relevant_items)
                    )
                },
                "output_data": {
                    "focused_schema": focused_schema[:500],
                    "schema_map_preview": schema_map[:300],
                },
                "duration_ms": round((time.time() - t0) * 1000, 2),
            })

            # ── Step 3: Few-Shot Retrieval ─────────────────────────────────
            _step(3, "Few-Shot Retrieval")
            t0 = time.time()
            few_shot_examples = self.prompt_manager.get_few_shot_examples(
                question, db_id, difficulty
            )
            trace.append({
                "step": "Few-Shot Retrieval",
                "input_data": {"difficulty": difficulty},
                "output_data": {"examples_preview": few_shot_examples[:500]},
                "duration_ms": round((time.time() - t0) * 1000, 2),
            })

            # ── Step 4: AST Generation ─────────────────────────────────────
            _step(4, "AST Generation")
            t0 = time.time()
            ast = self.ast_generator.generate(question, evidence, focused_schema)
            ast_gen_duration = round((time.time() - t0) * 1000, 2)
            trace.append({
                "step": "AST Generation",
                "input_data": {
                    "question": question,
                    "evidence": evidence[:200],
                },
                "output_data": {
                    "ast": ast,
                    "parse_error": ast.get("parse_error", False),
                },
                "duration_ms": ast_gen_duration,
            })

            # ── Step 5: AST Validation + Repair ────────────────────────────
            _step(5, "AST Validation & Repair")
            t0 = time.time()
            schema_tables = parse_schema_for_validation(focused_schema)
            db_schema = self.schema_linker.db_info_map.get(db_id, {})
            foreign_keys = parse_foreign_keys(db_schema, set(schema_tables.keys()))

            ast_valid = False
            repair_iterations = 0
            validation_history = []

            for iteration in range(MAX_AST_REPAIR_ITERATIONS):
                validation = ASTValidator.validate(ast, schema_tables, foreign_keys)
                validation_history.append({
                    "iteration": iteration + 1,
                    "valid": validation["valid"],
                    "errors": validation["errors"],
                    "warnings": validation["warnings"],
                })

                if is_cancelled and is_cancelled():
                    return {"generated_sql": "", "error": "Evaluation cancelled by user"}

                if validation["valid"]:
                    ast_valid = True
                    break

                repair_iterations += 1
                ast = ASTRepair.repair(ast, validation, schema_tables, foreign_keys)

            trace.append({
                "step": "AST Validation & Repair",
                "input_data": {"max_iterations": MAX_AST_REPAIR_ITERATIONS},
                "output_data": {
                    "valid": ast_valid,
                    "repair_iterations": repair_iterations,
                    "validation_history": validation_history,
                    "final_ast": ast,
                },
                "duration_ms": round((time.time() - t0) * 1000, 2),
            })

            # ── Step 6: Prompt Assembly ────────────────────────────────────
            _step(6, "Prompt Assembly")
            ast_json_str = json.dumps(ast, indent=2, default=str)
            full_context = {
                "focused_schema": focused_schema,
                "schema_map": schema_map,
                "question": question,
                "evidence": evidence,
                "few_shot_examples": few_shot_examples,
                "ast_json": ast_json_str,
            }
            sql_prompt = self.sql_gen_template.format(**full_context)

            # ── Step 7: Multi-Candidate SQL Generation ─────────────────────
            _step(7, "Multi-Candidate Generation")
            t0 = time.time()
            raw_candidates = self.llm.generate_candidates(
                sql_prompt, n=NUM_CANDIDATES,
                temperatures=[0.0, 0.3, 0.7],
            )
            candidate_sqls = []
            for raw in raw_candidates:
                sql = self._extract_sql(raw)
                if sql:
                    candidate_sqls.append(sql)

            # De-duplicate
            seen = set()
            unique_candidates = []
            for sql in candidate_sqls:
                normalized = sql.strip().lower()
                if normalized not in seen:
                    seen.add(normalized)
                    unique_candidates.append(sql)

            gen_duration = round((time.time() - t0) * 1000, 2)
            trace.append({
                "step": "Multi-Candidate SQL Generation",
                "input_data": {
                    "prompt_length": len(sql_prompt),
                    "num_candidates_requested": NUM_CANDIDATES,
                    "temperatures": [0.0, 0.3, 0.7],
                },
                "output_data": {
                    "candidates_generated": len(raw_candidates),
                    "unique_candidates": len(unique_candidates),
                    "candidates": unique_candidates,
                },
                "duration_ms": gen_duration,
            })

            if is_cancelled and is_cancelled():
                return {"generated_sql": "", "error": "Evaluation cancelled by user"}

            if not unique_candidates:
                raise RuntimeError("All candidate SQL generations returned empty results")

            # ── Step 8: Candidate Ranking ──────────────────────────────────
            _step(8, "Candidate Ranking")
            db_path = str(self.databases_path / db_id / f"{db_id}.sqlite")
            t0 = time.time()
            ranking = CandidateRanker.rank_candidates(unique_candidates, db_path)
            ranking_duration = round((time.time() - t0) * 1000, 2)

            best_sql = ranking["best_sql"]
            best_result = ranking["best_result"]

            trace.append({
                "step": "Candidate Ranking (Execution Agreement)",
                "input_data": {"candidates_count": len(unique_candidates)},
                "output_data": {
                    "ranking_method": ranking["ranking_method"],
                    "agreement_groups": ranking.get("agreement_groups", 0),
                    "majority_size": ranking.get("majority_size", 0),
                    "best_sql": best_sql,
                    "candidates_detail": ranking.get("all_candidates", []),
                },
                "duration_ms": ranking_duration,
            })

            if best_result and best_result.get("success"):
                if is_cancelled and is_cancelled():
                    return {"generated_sql": "", "error": "Evaluation cancelled by user"}
                trace.append({
                    "step": "Final Validation",
                    "input_data": {"sql": best_sql},
                    "output_data": {
                        "status": "SUCCESS",
                        "row_count": best_result.get("row_count", 0),
                        "method": f"execution agreement ({ranking.get('majority_size', 1)}/{len(unique_candidates)} candidates agreed)",
                    },
                    "duration_ms": 0,
                })
                return {
                    "success": True,
                    "sql_query": best_sql,
                    "generated_sql": best_sql,
                    "stage": "ranked",
                    "execution_result": best_result.get("rows"),
                    "column_names": best_result.get("columns"),
                    "context": full_context,
                    "agent_trace": trace,
                    "pipeline_duration_ms": round((time.time() - pipeline_start) * 1000, 2),
                }

            # ── Step 9: Iterative Refinement ───────────────────────────────
            _step(9, "Iterative Refinement")
            current_sql = best_sql
            previous_attempts = []
            final_result = None

            for attempt in range(1, MAX_REFINEMENT_ATTEMPTS + 1):
                if is_cancelled and is_cancelled():
                    return {"generated_sql": "", "error": "Evaluation cancelled by user"}

                exec_result = self._execute_and_get_results(current_sql, db_path)

                if exec_result["success"]:
                    trace.append({
                        "step": f"Refinement Attempt {attempt} — Success",
                        "input_data": {"sql": current_sql},
                        "output_data": {
                            "status": "SUCCESS",
                            "row_count": exec_result.get("row_count", 0),
                        },
                        "duration_ms": exec_result.get("duration_ms", 0),
                    })
                    final_result = exec_result
                    break

                error_msg = exec_result.get("error", "Unknown error")
                previous_attempts.append({
                    "attempt": attempt,
                    "sql": current_sql,
                    "error": error_msg,
                })

                trace.append({
                    "step": f"Refinement Attempt {attempt} — Failed",
                    "input_data": {"sql": current_sql},
                    "output_data": {"status": "FAILED", "error": error_msg},
                    "duration_ms": exec_result.get("duration_ms", 0),
                })

                attempts_str = "\n".join(
                    f"Attempt {a['attempt']}:\nSQL: {a['sql']}\nError: {a['error']}\n"
                    for a in previous_attempts[:-1]
                ) or "None"

                refine_prompt = self.refine_template.format(
                    question=question,
                    focused_schema=focused_schema,
                    failed_sql=current_sql,
                    error=error_msg,
                    attempt_number=attempt,
                    max_attempts=MAX_REFINEMENT_ATTEMPTS,
                    previous_attempts=attempts_str,
                )

                t0 = time.time()
                refined_text = self.llm.generate(refine_prompt)
                refined_sql = self._extract_sql(refined_text)
                trace.append({
                    "step": f"SQL Refinement LLM Call #{attempt}",
                    "input_data": {
                        "error": error_msg,
                        "prompt_length": len(refine_prompt),
                        "attempt": attempt,
                    },
                    "output_data": {"refined_sql": refined_sql},
                    "duration_ms": round((time.time() - t0) * 1000, 2),
                })

                if refined_sql:
                    current_sql = refined_sql
                else:
                    break

            if final_result and final_result["success"]:
                return {
                    "success": True,
                    "sql_query": current_sql,
                    "generated_sql": current_sql,
                    "stage": "refined",
                    "execution_result": final_result.get("rows"),
                    "column_names": final_result.get("columns"),
                    "context": full_context,
                    "agent_trace": trace,
                    "pipeline_duration_ms": round((time.time() - pipeline_start) * 1000, 2),
                }

            return {
                "success": False,
                "sql_query": current_sql,
                "generated_sql": current_sql,
                "stage": "refinement_exhausted",
                "error": previous_attempts[-1]["error"] if previous_attempts else "Unknown",
                "refinement_attempts": len(previous_attempts),
                "context": full_context,
                "agent_trace": trace,
                "pipeline_duration_ms": round((time.time() - pipeline_start) * 1000, 2),
            }

        except Exception as e:
            logger.error(f"Agent error for Q_ID {sample_id}: {e}", exc_info=True)
            trace.append({
                "step": "Pipeline Error",
                "input_data": {},
                "output_data": {"error": str(e)},
                "duration_ms": 0,
            })
            return {
                "success": False,
                "sql_query": None,
                "generated_sql": None,
                "stage": "error",
                "error": str(e),
                "context": full_context,
                "agent_trace": trace,
                "pipeline_duration_ms": round((time.time() - pipeline_start) * 1000, 2),
            }

    def _extract_sql(self, text: str) -> str:
        """Extract SQL from LLM response, stripping markdown fences."""
        if not text:
            return ""
        sql = text.strip()
        if "```sql" in sql:
            sql = sql.split("```sql")[-1]
        if "```" in sql:
            sql = sql.split("```")[0]
        sql = sql.strip()
        lines = [l for l in sql.split("\n") if not l.strip().startswith("--")]
        return "\n".join(lines).strip()

    def _execute_and_get_results(self, sql: str, db_path: str, limit: int = 100) -> Dict:
        """Execute SQL and return results with column names."""
        if not sql:
            return {"success": False, "error": "Empty SQL query", "duration_ms": 0}
        t0 = time.time()
        try:
            with sqlite3.connect(db_path, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute(sql)
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                rows = cursor.fetchmany(limit)
                rows = [list(row) for row in rows]
            return {
                "success": True, "rows": rows, "columns": columns,
                "row_count": len(rows), "duration_ms": round((time.time() - t0) * 1000, 2),
            }
        except Exception as e:
            return {
                "success": False, "error": str(e),
                "duration_ms": round((time.time() - t0) * 1000, 2),
            }
