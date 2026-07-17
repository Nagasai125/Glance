"""
Pydantic request/response schemas for all API endpoints.
Merges BIRD-Bench and PRISM schemas.
"""
from pydantic import BaseModel, Field
from typing import List, Dict, Any, Optional


# ==============================================================================
# BIRD-Bench Schema Explorer
# ==============================================================================
class ColumnInfo(BaseModel):
    name: str
    original_name: str
    type: str
    description: Optional[str] = None
    value_description: Optional[str] = None
    total_rows: Optional[int] = None
    distinct_count: Optional[int] = None
    sample_values: Optional[List[str]] = None


class TableInfo(BaseModel):
    name: str
    original_name: str
    columns: List[ColumnInfo] = []
    row_count: Optional[int] = None


class ForeignKey(BaseModel):
    from_table: str
    from_column: str
    to_table: str
    to_column: str


class DatabaseSchema(BaseModel):
    db_id: str
    tables: List[TableInfo] = []
    foreign_keys: List[ForeignKey] = []


class DatabaseSummary(BaseModel):
    db_id: str
    table_count: int
    total_columns: int
    has_descriptions: bool


# ==============================================================================
# BIRD-Bench Query Agent
# ==============================================================================
class QueryRequest(BaseModel):
    question: str = Field(..., description="Natural language question to convert to SQL")
    db_id: str = Field(..., description="Target database ID")
    evidence: Optional[str] = Field(default="", description="Hint/evidence for the question")
    difficulty: Optional[str] = Field(default="moderate", description="Difficulty level")


class ExecuteSQLRequest(BaseModel):
    sql: str = Field(..., description="SQL query to execute")
    db_id: str = Field(..., description="Target database ID")


class AgentTrace(BaseModel):
    step: str
    input_data: Optional[Any] = None
    output_data: Optional[Any] = None
    duration_ms: Optional[float] = None


class QueryResponse(BaseModel):
    success: bool
    sql_query: Optional[str] = None
    stage: str = "generation"
    execution_result: Optional[List[List[Any]]] = None
    column_names: Optional[List[str]] = None
    error: Optional[str] = None
    agent_trace: List[AgentTrace] = []
    context: Dict[str, Any] = {}


class SQLExecutionResponse(BaseModel):
    success: bool
    result: Optional[List[List[Any]]] = None
    column_names: Optional[List[str]] = None
    error: Optional[str] = None
    row_count: int = 0


# ==============================================================================
# BIRD-Bench Evaluation
# ==============================================================================
class EvaluationRequest(BaseModel):
    run_full: bool = False
    samples_per_difficulty: int = 1
    db_ids: Optional[List[str]] = None


class EvaluationSampleResult(BaseModel):
    question_id: int
    db_id: str
    question: str
    evidence: str = ""
    difficulty: str
    gold_sql: str
    predicted_sql: str
    ex_score: float
    f1_score: float
    ves_score: float
    gold_output: Optional[str] = None
    predicted_output: Optional[str] = None
    context_passed: Dict[str, Any] = {}


class DifficultyScores(BaseModel):
    simple: float = 0.0
    moderate: float = 0.0
    challenging: float = 0.0
    all: float = 0.0


class EvaluationResult(BaseModel):
    run_id: str
    timestamp: str
    total_samples: int
    ex_scores: DifficultyScores
    f1_scores: DifficultyScores
    ves_scores: DifficultyScores
    detailed_results: List[EvaluationSampleResult] = []
    duration_seconds: float = 0.0


# ==============================================================================
# Configuration
# ==============================================================================
class LLMConfigRequest(BaseModel):
    provider: str = Field(..., description="LLM provider: 'openai', 'gemini', etc.")
    model_name: str = Field(..., description="Model name")
    api_key: Optional[str] = Field(default=None, description="API key (only set if changing)")


class LLMConfigResponse(BaseModel):
    provider: str
    model_name: str
    api_key_set: bool
    available_models: Dict[str, List[str]] = {
        "openai": ["gpt-4o", "gpt-4-turbo", "gpt-4o-mini", "o3-mini"],
        "gemini": ["gemini-2.5-pro", "gemini-2.0-flash", "gemini-1.5-pro-latest"],
    }


class RunSummary(BaseModel):
    run_id: str
    timestamp: str
    total_samples: int
    ex_all: float
    f1_all: float
    ves_all: float
    provider: str
    model_name: str
    duration_seconds: float = 0.0


# ==============================================================================
# PRISM Insights
# ==============================================================================
class ProcessSourceRequest(BaseModel):
    source_config: Dict[str, Any]


class InsightsRequest(BaseModel):
    session_id: str
    question: str
    history: str
    source_config: Dict[str, Any]
    data_context: str
    summary: str


class StartModelingRequest(BaseModel):
    session_id: str
    task_description: str
    source_config: Dict[str, Any]
    data_context: str


class ExecuteModelingRequest(BaseModel):
    session_id: str


class ExportReportRequest(BaseModel):
    source_name: str
    chat_history: List[Dict[str, Any]]


# ==============================================================================
# NL2Dash Orchestrator
# ==============================================================================
class DashboardWidget(BaseModel):
    """A single widget in the dashboard."""
    widget_type: str  # "kpi", "bar_chart", "line_chart", "pie_chart", "table", "heatmap", "scatter", "narrative"
    title: str
    data: Any = None
    config: Dict[str, Any] = {}
    col_span: int = 1  # grid columns this widget spans (1-4)
    row_span: int = 1  # grid rows


class DashboardLayout(BaseModel):
    """Dynamically composed dashboard layout."""
    layout_type: str  # "kpi_summary", "comparison", "time_series", "detailed_analysis", "overview"
    columns: int = 4   # grid columns
    title: str
    subtitle: Optional[str] = None
    widgets: List[DashboardWidget] = []
    narrative: Optional[str] = None


class OrchestratorRequest(BaseModel):
    query: str = Field(..., description="Natural language query for dashboard generation")
    db_id: str = Field(..., description="Target database ID")
    session_id: Optional[str] = None


class OrchestratorResponse(BaseModel):
    success: bool
    dashboard: Optional[DashboardLayout] = None
    sql_queries: List[Dict[str, Any]] = []
    insights: Optional[str] = None
    error: Optional[str] = None
    html: Optional[str] = None
    agent_trace: List[AgentTrace] = []
