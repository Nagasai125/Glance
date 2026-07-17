"""
AST (Abstract Syntax Tree) service for structured query decomposition.
"""
import json
import logging
import re
from typing import Dict, Any, List, Tuple
from difflib import get_close_matches

from backend.services.llm_service import LLMService
from backend.services.prompt_manager import PromptManager

logger = logging.getLogger("Text2SQL")

VALID_AGG_FUNCTIONS = {"COUNT", "SUM", "AVG", "MIN", "MAX"}
VALID_OPERATORS = {"=", "!=", ">", "<", ">=", "<=", "LIKE", "IN", "NOT IN", "BETWEEN", "IS NULL", "IS NOT NULL"}
VALID_JOIN_TYPES = {"INNER", "LEFT", "RIGHT", "CROSS"}


class ASTGenerator:
    def __init__(self, llm: LLMService):
        self.llm = llm
        self.template = PromptManager.load_prompt_template("ast_generation")

    def generate(self, question: str, evidence: str, focused_schema: str) -> Dict[str, Any]:
        prompt = self.template.format(question=question, evidence=evidence, focused_schema=focused_schema)
        response = self.llm.generate(prompt, is_json=True)
        try:
            ast = json.loads(response)
            defaults = {"intent": "", "tables": [], "columns": {}, "joins": [], "conditions": [], "aggregations": [], "group_by": [], "having": [], "order_by": [], "limit": None, "distinct": False, "subqueries": []}
            for key, default in defaults.items():
                if key not in ast:
                    ast[key] = default
            return ast
        except (json.JSONDecodeError, TypeError) as e:
            logger.warning(f"AST generation returned invalid JSON: {e}")
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                try:
                    return json.loads(json_match.group())
                except json.JSONDecodeError:
                    pass
            return {"intent": question, "tables": [], "columns": {}, "joins": [], "conditions": [], "aggregations": [], "group_by": [], "having": [], "order_by": [], "limit": None, "distinct": False, "subqueries": [], "parse_error": True}


class ASTValidator:
    @staticmethod
    def validate(ast: Dict[str, Any], schema_tables: Dict[str, List[str]], foreign_keys: List[Tuple[str, str]] = None) -> Dict[str, Any]:
        errors, warnings = [], []
        schema_tables_lower = {t.lower(): [c.lower() for c in cols] for t, cols in schema_tables.items()}
        table_name_map = {t.lower(): t for t in schema_tables.keys()}
        for table in ast.get("tables", []):
            if table.lower() not in schema_tables_lower:
                errors.append(f"Table '{table}' not found in schema. Available: {list(schema_tables.keys())}")
        for table, cols in ast.get("columns", {}).items():
            table_l = table.lower()
            if table_l not in schema_tables_lower:
                errors.append(f"Table '{table}' for columns not found in schema")
                continue
            for col in cols:
                if col.lower() not in schema_tables_lower[table_l]:
                    errors.append(f"Column '{col}' not found in table '{table}'. Available: {schema_tables.get(table_name_map.get(table_l, table), [])}")
        for join in ast.get("joins", []):
            for key in ["from", "to"]:
                ref = join.get(key, "")
                if "." in ref:
                    tbl, col = ref.rsplit(".", 1)
                    if tbl.lower() not in schema_tables_lower:
                        errors.append(f"Join reference '{ref}': table '{tbl}' not found")
                    elif col.lower() not in schema_tables_lower[tbl.lower()]:
                        errors.append(f"Join reference '{ref}': column '{col}' not in table '{tbl}'")
            join_type = join.get("type", "INNER").upper()
            if join_type not in VALID_JOIN_TYPES:
                warnings.append(f"Non-standard join type: '{join_type}'")
        for agg in ast.get("aggregations", []):
            func = agg.get("function", "").upper()
            if func not in VALID_AGG_FUNCTIONS:
                errors.append(f"Invalid aggregation function: '{func}'.")
        if ast.get("aggregations") and not ast.get("group_by"):
            non_agg_cols = []
            for table, cols in ast.get("columns", {}).items():
                for col in cols:
                    is_aggregated = any(a.get("column", "").lower() in [col.lower(), f"{table}.{col}".lower()] for a in ast.get("aggregations", []))
                    if not is_aggregated:
                        non_agg_cols.append(f"{table}.{col}")
            if non_agg_cols:
                warnings.append(f"Aggregation used without GROUP BY. Non-aggregated columns: {non_agg_cols}")
        for cond in ast.get("conditions", []):
            op = cond.get("operator", "").upper()
            if op not in VALID_OPERATORS:
                errors.append(f"Invalid operator: '{op}'.")
        return {"valid": len(errors) == 0, "errors": errors, "warnings": warnings}


class ASTRepair:
    @staticmethod
    def repair(ast: Dict[str, Any], validation_result: Dict[str, Any], schema_tables: Dict[str, List[str]], foreign_keys: List[Tuple[str, str]] = None) -> Dict[str, Any]:
        if validation_result["valid"]:
            return ast
        all_table_names = list(schema_tables.keys())
        all_table_names_lower = [t.lower() for t in all_table_names]
        fixed_tables = []
        for table in ast.get("tables", []):
            if table.lower() not in all_table_names_lower:
                matches = get_close_matches(table.lower(), all_table_names_lower, n=1, cutoff=0.6)
                if matches:
                    original_name = all_table_names[all_table_names_lower.index(matches[0])]
                    fixed_tables.append(original_name)
                else:
                    fixed_tables.append(table)
            else:
                fixed_tables.append(all_table_names[all_table_names_lower.index(table.lower())])
        ast["tables"] = fixed_tables
        fixed_columns = {}
        for table, cols in ast.get("columns", {}).items():
            table_l = table.lower()
            if table_l not in [t.lower() for t in all_table_names]:
                matches = get_close_matches(table_l, all_table_names_lower, n=1, cutoff=0.6)
                if matches:
                    table = all_table_names[all_table_names_lower.index(matches[0])]
                    table_l = table.lower()
            canonical_table = all_table_names[all_table_names_lower.index(table_l)] if table_l in all_table_names_lower else table
            available_cols = schema_tables.get(canonical_table, [])
            available_cols_lower = [c.lower() for c in available_cols]
            fixed_cols = []
            for col in cols:
                if col.lower() not in available_cols_lower:
                    matches = get_close_matches(col.lower(), available_cols_lower, n=1, cutoff=0.5)
                    if matches:
                        fixed_cols.append(available_cols[available_cols_lower.index(matches[0])])
                    else:
                        fixed_cols.append(col)
                else:
                    fixed_cols.append(available_cols[available_cols_lower.index(col.lower())])
            fixed_columns[canonical_table] = fixed_cols
        ast["columns"] = fixed_columns
        if ast.get("aggregations") and not ast.get("group_by"):
            non_agg_cols = []
            for table, cols in ast.get("columns", {}).items():
                for col in cols:
                    is_aggregated = any(a.get("column", "").lower() in [col.lower(), f"{table}.{col}".lower()] for a in ast.get("aggregations", []))
                    if not is_aggregated:
                        non_agg_cols.append(f"{table}.{col}")
            if non_agg_cols:
                ast["group_by"] = non_agg_cols
        if foreign_keys and ast.get("joins"):
            for join in ast["joins"]:
                from_ref = join.get("from", "")
                to_ref = join.get("to", "")
                if from_ref and to_ref:
                    continue
                from_table = from_ref.split(".")[0] if "." in from_ref else ""
                to_table = to_ref.split(".")[0] if "." in to_ref else ""
                for fk_from, fk_to in foreign_keys:
                    ft, fc = fk_from.split(".", 1) if "." in fk_from else ("", "")
                    tt, tc = fk_to.split(".", 1) if "." in fk_to else ("", "")
                    if ft.lower() == from_table.lower() and tt.lower() == to_table.lower():
                        join["from"] = fk_from
                        join["to"] = fk_to
                        break
        return ast


def parse_schema_for_validation(focused_schema: str) -> Dict[str, List[str]]:
    schema_tables = {}
    current_table = None
    for line in focused_schema.split("\n"):
        line = line.strip()
        if line.startswith("Table:"):
            current_table = line.replace("Table:", "").strip()
            schema_tables[current_table] = []
        elif line.startswith("- Column:") and current_table:
            col_name = line.replace("- Column:", "").strip()
            if "(" in col_name:
                col_name = col_name[:col_name.index("(")].strip()
            schema_tables[current_table].append(col_name)
    return schema_tables


def parse_foreign_keys(db_schema: Dict, focused_tables: set) -> List[Tuple[str, str]]:
    fks = []
    for fk in db_schema.get("foreign_keys", []):
        if not isinstance(fk, (list, tuple)) or len(fk) != 2:
            continue
        col_idx_from, col_idx_to = fk
        if not all(isinstance(idx, int) and idx < len(db_schema['column_names']) for idx in [col_idx_from, col_idx_to]):
            continue
        tbl_idx_from = db_schema["column_names"][col_idx_from][0]
        tbl_idx_to = db_schema["column_names"][col_idx_to][0]
        tbl_from = db_schema["table_names"][tbl_idx_from]
        tbl_to = db_schema["table_names"][tbl_idx_to]
        col_from = db_schema["column_names"][col_idx_from][1]
        col_to = db_schema["column_names"][col_idx_to][1]
        fks.append((f"{tbl_from}.{col_from}", f"{tbl_to}.{col_to}"))
    return fks
