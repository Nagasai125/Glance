"""
PRISM Agent Definitions — extracted from prism_api.py.
All PRISM agents and core services (excluding RAG Factory).
Uses the unified LLM service from BIRD-Bench for multi-provider support.
"""
import os
import io
import sys
import json
import uuid
import shutil
import logging
import tempfile
import subprocess
from contextlib import redirect_stdout
from pathlib import Path
from typing import List, Dict, Union, Any, Optional

import pandas as pd
from openpyxl import load_workbook

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

import sqlalchemy
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import URL

from backend.config import settings

logger = logging.getLogger("NL2Dash.PRISM")

# ==============================================================================
# Prompt Loader
# ==============================================================================
_prompt_cache: Dict[str, str] = {}
PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


def load_prompt(prompt_name: str) -> str:
    if prompt_name in _prompt_cache:
        return _prompt_cache[prompt_name]
    file_path = PROMPTS_DIR / f"{prompt_name}.txt"
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            prompt_content = f.read()
        _prompt_cache[prompt_name] = prompt_content
        return prompt_content
    except Exception as e:
        raise ValueError(f"Could not load prompt '{prompt_name}': {e}")


# ==============================================================================
# Core Services
# ==============================================================================
class DataAnalysisService:
    def analyze_dataset(self, file_path: Path) -> str:
        try:
            df = pd.read_csv(file_path)
            profile = "--- Dataset Profile ---\n\n"
            profile += "1. Sample Data (first 5 rows):\n"
            profile += df.head().to_string()
            profile += "\n\n"
            profile += "2. Dataframe Info:\n"
            info_buffer = io.StringIO()
            df.info(buf=info_buffer)
            profile += info_buffer.getvalue()
            profile += "\n"
            profile += "3. Summary Statistics:\n"
            profile += df.describe().to_string()
            profile += "\n\n"
            profile += "4. Column Names:\n"
            profile += ", ".join(df.columns.tolist())
            profile += "\n\n--- End of Profile ---"
            return profile
        except Exception as e:
            return f"Error analyzing dataset: {e}"


class ExcelLoaderService:
    def get_sheets(self, file_path: Union[str, Path]) -> List[str]:
        try:
            wb = load_workbook(filename=file_path, read_only=True, data_only=True)
            return [s.title for s in wb.worksheets if s.sheet_state == "visible"]
        except Exception as e:
            raise ValueError(f"Could not process Excel file '{file_path}': {e}")


class MarkdownConverterService:
    def convert(self, file_path: Union[str, Path], sheets: List[str]) -> str:
        from xl2md import ConverterOptions, ExcelToMarkdownConverter
        source_path = Path(file_path)
        out_dir = Path(settings.PROCESSED_DIR) / source_path.stem
        out_dir.mkdir(exist_ok=True, parents=True)
        all_md_content = []
        for sheet_name in sheets:
            try:
                converter = ExcelToMarkdownConverter(str(source_path), ConverterOptions(out_dir=str(out_dir)))
                written_files = converter.convert(sheet_names=[sheet_name])
                if written_files:
                    md_content = Path(written_files[0]).read_text(encoding='utf-8')
                    all_md_content.append(f"--- SHEET: {sheet_name} ---\n{md_content}")
            except Exception:
                logger.exception(f"Failed to convert sheet '{sheet_name}'.")
        return "\n\n".join(all_md_content)


class DBHandlerService:
    def __init__(self, db_config: Dict[str, Any]):
        db_type = db_config.get("type")
        try:
            if db_type == "mysql":
                conn_url = URL.create(drivername="mysql+mysqlconnector", username=db_config['username'], password=db_config['password'], host=db_config['host'], port=db_config['port'], database=db_config['database'])
            elif db_type == "postgresql":
                conn_url = URL.create(drivername="postgresql+psycopg2", username=db_config['username'], password=db_config['password'], host=db_config['host'], port=db_config['port'], database=db_config['database'])
            elif db_type == "sqlite":
                conn_url = f"sqlite:///{db_config['path']}"
            else:
                raise ValueError("Unsupported DB type.")
            self.engine = create_engine(conn_url)
            with self.engine.connect() as connection:
                self.inspector = inspect(self.engine)
        except Exception as e:
            logger.error(f"Database connection failed for {db_type}: {e}")
            raise ConnectionError(f"Failed to connect to {db_type} database. Details: {e}")

    def get_schema_as_str(self) -> str:
        schema_str = ""
        for table_name in self.inspector.get_table_names():
            schema_str += f"Table: {table_name}\nColumns:\n"
            for col in self.inspector.get_columns(table_name):
                schema_str += f"  - {col['name']} ({str(col['type'])})\n"
            schema_str += "\n"
        return schema_str

    def execute_query(self, query: str) -> pd.DataFrame:
        with self.engine.connect() as conn:
            result = conn.execute(text(query))
            return pd.DataFrame(result.fetchall(), columns=result.keys())


class CodeExecutorService:
    def run_plot_code(self, code: str) -> Dict[str, Any]:
        stdout_buffer = io.StringIO()
        try:
            with redirect_stdout(stdout_buffer):
                exec(code, {"plt": plt, "pd": pd})
            fig_nums = plt.get_fignums()
            if not fig_nums:
                return {"error": "No plot was generated by the code.", "plot_path": None}
            fig = plt.figure(fig_nums[0])
            plot_path = Path(settings.PLOTS_DIR) / f"plot_{uuid.uuid4()}.png"
            fig.savefig(plot_path)
            return {"error": None, "plot_path": str(plot_path)}
        except Exception as e:
            return {"error": str(e), "plot_path": None}
        finally:
            plt.close('all')

    def run_ml_pipeline_code(self, code: str, requirements: str, readme: str, dataset_path: Path, session_id: str) -> Dict[str, Any]:
        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            (temp_path / "artifacts").mkdir()
            pipeline_script_path = temp_path / "pipeline.py"
            pipeline_script_path.write_text(code, encoding='utf-8')
            requirements_path = temp_path / "requirements.txt"
            requirements_path.write_text(requirements, encoding='utf-8')
            readme_path = temp_path / "README.md"
            readme_path.write_text(readme, encoding='utf-8')
            shutil.copy(dataset_path, temp_path / "dataset.csv")

            try:
                pip_command = [sys.executable, "-m", "pip", "install", "-r", str(requirements_path)]
                install_process = subprocess.run(pip_command, cwd=temp_dir, capture_output=True, text=True, timeout=300)
                if install_process.returncode != 0:
                    log_output = f"--- DEPENDENCY INSTALLATION FAILED ---\n\n--- STDOUT ---\n{install_process.stdout}\n\n--- STDERR ---\n{install_process.stderr}"
                    return {"success": False, "log": log_output, "artifacts": {}}

                run_command = [sys.executable, str(pipeline_script_path)]
                run_process = subprocess.run(run_command, cwd=temp_dir, capture_output=True, text=True, timeout=600)
                log_output = f"--- PIPELINE EXECUTION LOG ---\n--- STDOUT ---\n{run_process.stdout}\n\n--- STDERR ---\n{run_process.stderr}"

                if run_process.returncode != 0:
                    return {"success": False, "log": log_output, "artifacts": {}}

                artifacts = {}
                session_artifact_dir = Path(settings.ARTIFACTS_DIR) / session_id
                session_artifact_dir.mkdir(exist_ok=True)
                for item in (temp_path / "artifacts").iterdir():
                    dest_path = session_artifact_dir / item.name
                    shutil.copy(item, dest_path)
                    artifacts[item.name] = str(dest_path)
                return {"success": True, "log": log_output, "artifacts": artifacts}
            except Exception as e:
                return {"success": False, "log": f"An unexpected error occurred: {e}", "artifacts": {}}


# ==============================================================================
# Agent Definitions (using unified LLM service)
# ==============================================================================
class BaseAgent:
    """
    PRISM agent base class. Uses the unified LLM service from backend.services.llm_service
    for multi-provider support (Gemini, OpenAI, Groq, Anthropic).
    """
    def __init__(self, agent_name: str, llm_service=None):
        self.agent_name = agent_name
        self.llm_service = llm_service
        self.system_prompt = load_prompt(agent_name)

    def invoke(self, user_prompt: str, **kwargs: Any) -> str:
        full_prompt = f"{self.system_prompt}\n\n{user_prompt}"
        response = self.llm_service.generate(full_prompt)
        return response or ""


class SummarizerAgent(BaseAgent):
    def summarize(self, context: str) -> str:
        return self.invoke(context)


class RouterAgent(BaseAgent):
    def route(self, question: str, context: str, history: str, source_type: str) -> Dict[str, Any]:
        prompt = f"Source Type: '{source_type}'\n\nPrevious Conversation:\n{history}\n\nData Context Summary:\n{context}\n\nCurrent User Question:\n{question}"
        response_str = self.invoke(prompt)
        try:
            return json.loads(response_str)
        except json.JSONDecodeError:
            # Try to extract JSON from the response
            import re
            json_match = re.search(r'\{.*\}', response_str, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            return {"requires_sql": False, "requires_plot": False, "contextualized_question": question}


class SQLGeneratorAgent(BaseAgent):
    def generate(self, question: str, schema: str, dialect: str) -> str:
        prompt = f"User Question: {question}\nSQL Dialect: {dialect}\nSchema:\n{schema}"
        return self.invoke(prompt)


class CodeGenAgent(BaseAgent):
    def generate(self, question: str, context: str) -> str:
        prompt = f"Context:\n{context}\n\nQuestion:\n{question}\n"
        code = self.invoke(prompt)
        return code.strip().replace("```python", "").replace("```", "")


class InsightsAgent(BaseAgent):
    def generate(self, question: str, context: str, plot_info: str = "", schema: str = "") -> str:
        prompt = f"""User Question: {question}

Database Schema:
{schema}

Data Context / Query Results:
{context}
{plot_info}

Please provide your analytical insight based on the Data Context.
Then, AT THE VERY END OF YOUR RESPONSE, you MUST provide exactly 3 follow-up questions that the user could ask next to dig deeper. 
CRITICAL: The follow-up questions MUST strictly adhere to the provided Database Schema. Only ask about columns, tables, or relationships that actually exist.
Format them EXACTLY like this on new lines:
[FOLLOW-UP: First question here]
[FOLLOW-UP: Second question here]
[FOLLOW-UP: Third question here]
"""
        return self.invoke(prompt)


class ModelingPlannerAgent(BaseAgent):
    def plan(self, task: str, data_context: str, source_type: str, data_profile: str) -> Dict[str, Any]:
        prompt = f"User Task: {task}\n\nData Source Type: {source_type}\n\nData Context/Schema:\n{data_context}\n\nData Profile:\n{data_profile}"
        response_str = self.invoke(prompt)
        try:
            return json.loads(response_str)
        except json.JSONDecodeError:
            import re
            json_match = re.search(r'\{.*\}', response_str, re.DOTALL)
            if json_match:
                return json.loads(json_match.group())
            return {"plan": response_str, "requirements_txt": "", "readme_md": ""}


class ModelingCodeGenAgent(BaseAgent):
    def generate(self, plan: str, data_profile: str) -> str:
        prompt = f"""ML Development Plan:
{plan}

Data Profile:
{data_profile}

Write the complete Python pipeline code using pandas and scikit-learn.
CRITICAL CONSTRAINTS:
1. DO NOT strictly use `df.dropna()`. Use `SimpleImputer(strategy='most_frequent')` or `median` to handle NaNs contextually.
2. If the dataset shrinks to 0 rows after preprocessing, you MUST provide a fallback that generates a dummy variable or skips filtering so `model.fit()` does not crash with `ValueError: The dataset is empty`.
3. Wrap your `fit` block in a `if len(df) > 0:` check defensively."""
        code = self.invoke(prompt)
        return code.strip().replace("```python", "").replace("```", "")


class ModelingCorrectorAgent(BaseAgent):
    def correct(self, original_code: str, error_log: str) -> str:
        prompt = f"Original Code:\n```python\n{original_code}\n```\n\nError Log:\n{error_log}"
        code = self.invoke(prompt)
        return code.strip().replace("```python", "").replace("```", "")


class DependencyAnalyzerAgent(BaseAgent):
    def analyze(self, code: str) -> str:
        return self.invoke(code)


class ReportGeneratorAgent(BaseAgent):
    def generate(self, source_name: str, chat_history: str) -> str:
        prompt = f"Source Name: {source_name}\n\nChat History:\n{chat_history}"
        return self.invoke(prompt)
