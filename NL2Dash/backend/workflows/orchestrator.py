"""
NL2Dash Orchestrator Workflow.
Accepts a NL query, decomposes it into SQL queries + visualization specs,
executes them, and assembles a structured dashboard response.
"""
import json
import re
import sqlite3
import logging
from pathlib import Path
from typing import Dict, Any, List

from backend.config import settings
from backend.services.prism_agents import load_prompt
from backend.services.d3_generator import D3DashboardGenerator

logger = logging.getLogger("NL2Dash.Orchestrator")


class NL2DashOrchestrator:
    """
    Orchestrator that:
    1. Takes a NL query + db_id
    2. Uses LLM to plan SQL queries and dashboard layout
    3. Executes SQL queries
    4. Returns a structured dashboard spec
    """

    def __init__(self, llm_service, schema_linker=None, metadata_service=None):
        self.llm_service = llm_service
        self.schema_linker = schema_linker
        self.metadata_service = metadata_service
        self.system_prompt = load_prompt("orchestrator_agent")

    def orchestrate(self, query: str, db_id: str) -> Dict[str, Any]:
        """Execute the full orchestration pipeline."""
        trace = []

        try:
            # 1. Get schema context
            schema_context = self._get_schema_context(db_id)

            # 2. Plan dashboard with LLM
            plan = self._plan_dashboard(query, schema_context, db_id)
            trace.append({"step": "Dashboard Planning", "output_data": plan})

            # 3. Execute SQL queries
            db_path = settings.databases_path / db_id / f"{db_id}.sqlite"
            widgets = []
            sql_results = []

            for sq in plan.get("sql_queries", []):
                sql = sq.get("sql", "")
                result = self._execute_sql(sql, str(db_path))
                sql_results.append({
                    "sql": sql,
                    "purpose": sq.get("purpose", ""),
                    "success": result.get("success", False),
                    "row_count": result.get("row_count", 0),
                })

                widget = {
                    "widget_type": sq.get("widget_type", "table"),
                    "title": sq.get("widget_title", sq.get("purpose", "Query Result")),
                    "data": {
                        "columns": result.get("columns", []),
                        "rows": result.get("rows", []),
                    },
                    "config": {},
                    "col_span": sq.get("col_span", 2),
                    "row_span": sq.get("row_span", 1),
                }

                # Configure KPI widgets
                if sq.get("widget_type") == "kpi" and result.get("rows"):
                    row = result["rows"][0]
                    widget["data"] = {
                        "value": row[0] if row else 0,
                        "label": result["columns"][0] if result.get("columns") else "",
                    }
                    widget["col_span"] = 1

                widgets.append(widget)

            # 4. Generate narrative if requested
            narrative = None
            if plan.get("narrative_prompt"):
                narrative = self._generate_narrative(
                    query, plan["narrative_prompt"], sql_results
                )

            # 5. Generate Autonomous D3 HTML bundle
            trace.append({"step": "Generating Autonomous D3 layout for Data", "output_data": "Consulting LLM for D3.js structure..."})
            html = self._generate_autonomous_dashboard(plan.get("title", "Dashboard"), sql_results, query)
            trace.append({"step": "D3 Build Complete", "output_data": "Generated custom HTML bundle."})

            return {
                "success": True,
                "dashboard": {
                    "layout_type": plan.get("layout_type", "overview"),
                    "columns": 4,
                    "title": plan.get("title", "Dashboard"),
                    "subtitle": plan.get("subtitle"),
                    "widgets": widgets,
                    "narrative": narrative,
                },
                "sql_queries": sql_results,
                "insights": narrative,
                "html": html,
                "agent_trace": trace,
            }

        except Exception as e:
            logger.error(f"Orchestration failed: {e}", exc_info=True)
            return {
                "success": False,
                "error": str(e),
                "dashboard": None,
                "sql_queries": [],
                "html": None,
                "agent_trace": trace,
            }

    def _get_schema_context(self, db_id: str) -> str:
        """Get schema context for the database."""
        if self.schema_linker:
            try:
                db_info = self.schema_linker.db_info_map.get(db_id, {})
                if db_info:
                    tables = db_info.get('table_names_original', [])
                    columns = db_info.get('column_names_original', [])
                    col_types = db_info.get('column_types', [])

                    schema_str = ""
                    for i, table_name in enumerate(tables):
                        schema_str += f"Table: {table_name}\nColumns:\n"
                        for j, (tbl_idx, col_name) in enumerate(columns):
                            if tbl_idx == i:
                                col_type = col_types[j] if j < len(col_types) else "TEXT"
                                schema_str += f"  - {col_name} ({col_type})\n"
                        schema_str += "\n"
                    return schema_str
            except Exception as e:
                logger.warning(f"Schema linker failed, falling back: {e}")

        # Fallback: read directly from SQLite
        db_path = settings.databases_path / db_id / f"{db_id}.sqlite"
        if not db_path.exists():
            return f"Database '{db_id}' not found."
        try:
            with sqlite3.connect(str(db_path)) as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
                tables = [row[0] for row in cursor.fetchall()]
                schema_str = ""
                for table in tables:
                    cursor.execute(f'PRAGMA table_info("{table}")')
                    cols = cursor.fetchall()
                    schema_str += f"Table: {table}\nColumns:\n"
                    for col in cols:
                        schema_str += f"  - {col[1]} ({col[2]})\n"
                    schema_str += "\n"
                return schema_str
        except Exception as e:
            return f"Error reading schema: {e}"

    def _plan_dashboard(self, query: str, schema: str, db_id: str) -> Dict[str, Any]:
        """Use LLM to plan dashboard structure after running Text2SQL."""
        # 1. First, invoke the true Text2SQL engine to get the exact query!
        from backend.dependencies import get_text2sql_agent, get_schema_linker
        linker = get_schema_linker()
        text2sql = get_text2sql_agent()
        
        # Link schema context directly (if using the BIRD-Bench pipeline)
        # Note: BIRD-Bench needs the exact string or we can just run text2sql.generate
        generated_sql = ""
        try:
            # Generate native SQL using the unified Query engine
            result = text2sql.process_query(query, db_id)
            generated_sql = result.get("sql", "")
        except Exception as e:
            logger.warning(f"Text2SQL Agent failed to parse, falling back: {e}")
            generated_sql = f"SELECT * FROM sqlite_master LIMIT 10" # Fallback

        # 2. Ask the Orchestrator LLM to wrap this authentic SQL into a widget plan
        dashboard_prompt = (
            f"Build a JSON dashboard plan for the following request.\n"
            f"User Query: {query}\n"
            f"Authentic SQL Generated by Engine: {generated_sql}\n\n"
            f"You MUST use this EXACT SQL in your `sql_queries[0].sql` block. Do not modify the SQL. "
            f"Pick the best `widget_type` (bar, line, kpi, table) for its output shape."
        )
        
        prompt = f"{self.system_prompt}\n\n--- Database Schema ---\n{schema}\n\n--- Dashboard Logic ---\n{dashboard_prompt}"
        response = self.llm_service.generate(prompt)

        try:
            return json.loads(response)
        except json.JSONDecodeError:
            json_match = re.search(r'\{.*\}', response, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            # Fallback: simple query block
            return {
                "layout_type": "detailed_analysis",
                "title": query[:60],
                "sql_queries": [{
                    "purpose": "Query result",
                    "sql": generated_sql,
                    "widget_type": "table",
                    "widget_title": "Results",
                    "col_span": 4,
                    "row_span": 1,
                }],
            }

    def _execute_sql(self, sql: str, db_path: str) -> Dict[str, Any]:
        """Execute SQL and return results."""
        if not sql:
            return {"success": False, "error": "Empty SQL", "rows": [], "columns": [], "row_count": 0}
        try:
            with sqlite3.connect(db_path, timeout=10) as conn:
                cursor = conn.cursor()
                cursor.execute(sql)
                columns = [desc[0] for desc in cursor.description] if cursor.description else []
                rows = [list(row) for row in cursor.fetchmany(200)]
            return {"success": True, "rows": rows, "columns": columns, "row_count": len(rows)}
        except Exception as e:
            return {"success": False, "error": str(e), "rows": [], "columns": [], "row_count": 0}

    def _generate_narrative(self, query: str, narrative_prompt: str, sql_results: List[Dict]) -> str:
        """Generate a narrative summary of the dashboard results."""
        results_summary = "\n".join(
            f"- {r['purpose']}: {r['row_count']} rows returned"
            for r in sql_results if r.get('success')
        )
        prompt = f"Query: {query}\n\n{narrative_prompt}\n\nResults:\n{results_summary}"
        return self.llm_service.generate(prompt)

    def _generate_autonomous_dashboard(self, title: str, sql_results: List[Dict[str, Any]], query: str) -> str:
        """Let the LLM dynamically write the entire D3.js HTML script string."""
        import json
        
        # Prepare data snippet for context (max 10 rows per result)
        data_context = []
        for r in sql_results:
            if r.get("success") and r.get("rows"):
                data_context.append({
                    "purpose": r.get("purpose", ""),
                    "columns": r.get("columns", []),
                    "sample_data": r["rows"][:10],
                    "total_rows": r["row_count"]
                })
        
        prompt = f"""
You are an expert Data Visualization Engineer using HTML and D3.js.
The user asked for: "{query}"

I have executed SQL against the database and obtained the following data structure:
{json.dumps(data_context, indent=2)}

REQUIREMENTS:
1. Write a COMPLETE, valid, and beautiful native HTML document.
2. Include <script src="https://d3js.org/d3.v7.min.js"></script>.
3. Include CSS styling for a modern, sleek Power BI/Tableau aesthetic (card based, clean headers).
4. Parse the provided data strictly matching the 'columns' and 'sample_data' keys. You must hardcode or dynamically serialize the Data Context given above as a JS object inside your script, and use it to render charts.
5. In your D3 scripts, build clear KPIs (big numbers) when appropriate, and interactive bar/line/scatter/tables for the rest.
6. The entire output must be inside a Markdown ```html block. Ensure it works straight out of the box in an iframe.
        """
        response = self.llm_service.generate(prompt)

        # Extract only the HTML string from the response
        match = re.search(r"```html\s*(.*?)\s*```", response, re.DOTALL | re.IGNORECASE)
        if match:
            return match.group(1)
        
        # Fallback if no block
        return response.strip()
