"""
Dependency injection: singleton services initialized on app startup.
Merges BIRD-Bench and PRISM service initialization.
"""
import json
import logging
from typing import Optional
from pathlib import Path

from backend.config import settings
from backend.services.llm_service import LLMService
from backend.services.metadata_service import MetadataService
from backend.services.schema_linker import SchemaLinker
from backend.services.prompt_manager import PromptManager
from backend.services.text2sql_agent import Text2SQLAgent
from backend.services.evaluation_service import EvaluationService
from backend.services.prism_agents import (
    SummarizerAgent, RouterAgent, SQLGeneratorAgent, CodeGenAgent,
    InsightsAgent, ModelingPlannerAgent, ModelingCodeGenAgent,
    ModelingCorrectorAgent, ReportGeneratorAgent,
    ExcelLoaderService, MarkdownConverterService, CodeExecutorService,
    DataAnalysisService, DBHandlerService,
)
from backend.workflows.orchestrator import NL2DashOrchestrator

logger = logging.getLogger("NL2Dash")

# ── BIRD-Bench Singletons ──
_llm_service: Optional[LLMService] = None
_metadata_service: Optional[MetadataService] = None
_schema_linker: Optional[SchemaLinker] = None
_prompt_manager: Optional[PromptManager] = None
_text2sql_agent: Optional[Text2SQLAgent] = None
_evaluation_service: Optional[EvaluationService] = None
_dev_tables_data = None

# ── PRISM Singletons ──
_summarizer_agent: Optional[SummarizerAgent] = None
_router_agent: Optional[RouterAgent] = None
_sql_generator_agent: Optional[SQLGeneratorAgent] = None
_code_gen_agent: Optional[CodeGenAgent] = None
_insights_agent: Optional[InsightsAgent] = None
_modeling_planner_agent: Optional[ModelingPlannerAgent] = None
_modeling_code_gen_agent: Optional[ModelingCodeGenAgent] = None
_modeling_corrector_agent: Optional[ModelingCorrectorAgent] = None
_report_generator_agent: Optional[ReportGeneratorAgent] = None
_excel_loader_service: Optional[ExcelLoaderService] = None
_md_converter_service: Optional[MarkdownConverterService] = None
_code_executor_service: Optional[CodeExecutorService] = None
_data_analysis_service: Optional[DataAnalysisService] = None

# ── Workflows ──
_data_insights_graph = None
_predictive_modeling_graph = None
_orchestrator: Optional[NL2DashOrchestrator] = None


def initialize_services():
    """Initialize all services. Called once on app startup."""
    global _llm_service, _metadata_service, _schema_linker
    global _prompt_manager, _text2sql_agent, _evaluation_service, _dev_tables_data
    global _summarizer_agent, _router_agent, _sql_generator_agent, _code_gen_agent
    global _insights_agent, _modeling_planner_agent, _modeling_code_gen_agent
    global _modeling_corrector_agent, _report_generator_agent
    global _excel_loader_service, _md_converter_service, _code_executor_service
    global _data_analysis_service
    global _data_insights_graph, _predictive_modeling_graph, _orchestrator

    logger.info("--- Initializing Glance Services ---")

    # ── 1. LLM Service (shared by BIRD-Bench + PRISM) ──
    try:
        api_key = settings.get_active_api_key()
    except ValueError:
        logger.warning("No API key configured for active provider. Some features will be unavailable.")
        api_key = ""

    _llm_service = LLMService(
        provider=settings.MODEL_PROVIDER,
        model_name=settings.MODEL_NAME,
        api_key=api_key,
    )

    # ── 2. BIRD-Bench Services ──
    _metadata_service = MetadataService(
        databases_path=settings.databases_path,
        cache_path=settings.metadata_cache_path,
    )

    _schema_linker = SchemaLinker(
        dev_tables_path=settings.dev_tables_path,
        metadata_service=_metadata_service,
        cache_path=settings.metadata_cache_path,
    )

    try:
        with open(settings.train_data_path, 'r', encoding='utf-8') as f:
            training_data = json.load(f)
        _prompt_manager = PromptManager(training_data, cache_path=settings.metadata_cache_path)
    except FileNotFoundError:
        logger.warning(f"Training data not found at {settings.train_data_path}. Few-shot disabled.")
        _prompt_manager = PromptManager([])

    _text2sql_agent = Text2SQLAgent(
        llm=_llm_service,
        schema_linker=_schema_linker,
        prompt_manager=_prompt_manager,
        databases_path=settings.databases_path,
    )

    _evaluation_service = EvaluationService()

    try:
        with open(settings.dev_tables_path, 'r', encoding='utf-8') as f:
            _dev_tables_data = json.load(f)
    except FileNotFoundError:
        logger.warning(f"Dev tables data not found at {settings.dev_tables_path}")
        _dev_tables_data = []

    # ── 3. PRISM Agents (all using unified LLM service) ──
    _summarizer_agent = SummarizerAgent("summarizer_agent", llm_service=_llm_service)
    _router_agent = RouterAgent("router_agent", llm_service=_llm_service)
    _sql_generator_agent = SQLGeneratorAgent("sql_generator_agent", llm_service=_llm_service)
    _code_gen_agent = CodeGenAgent("code_gen_agent", llm_service=_llm_service)
    _insights_agent = InsightsAgent("insights_agent", llm_service=_llm_service)
    _modeling_planner_agent = ModelingPlannerAgent("modeling_planner_agent", llm_service=_llm_service)
    _modeling_code_gen_agent = ModelingCodeGenAgent("modeling_code_gen_agent", llm_service=_llm_service)
    _modeling_corrector_agent = ModelingCorrectorAgent("modeling_corrector_agent", llm_service=_llm_service)
    _report_generator_agent = ReportGeneratorAgent("report_generator_agent", llm_service=_llm_service)

    _excel_loader_service = ExcelLoaderService()
    _md_converter_service = MarkdownConverterService()
    _code_executor_service = CodeExecutorService()
    _data_analysis_service = DataAnalysisService()

    # ── 4. LangGraph Workflows ──
    from backend.workflows.data_insights import build_data_insights_graph
    from backend.workflows.predictive_modeling import build_predictive_modeling_graph

    _data_insights_graph = build_data_insights_graph(
        router_agent=_router_agent,
        sql_generator_agent=_sql_generator_agent,
        code_gen_agent=_code_gen_agent,
        insights_agent=_insights_agent,
        code_executor_service=_code_executor_service,
        db_handler_class=DBHandlerService,
    )

    _predictive_modeling_graph = build_predictive_modeling_graph(
        modeling_planner_agent=_modeling_planner_agent,
        modeling_code_gen_agent=_modeling_code_gen_agent,
        modeling_corrector_agent=_modeling_corrector_agent,
        data_analysis_service=_data_analysis_service,
        code_executor_service=_code_executor_service,
        db_handler_class=DBHandlerService,
    )

    # ── 5. NL2Dash Orchestrator ──
    _orchestrator = NL2DashOrchestrator(
        llm_service=_llm_service,
        schema_linker=_schema_linker,
        metadata_service=_metadata_service,
    )

    # ── 6. Setup data directories ──
    for dir_path in [settings.DATA_DIR, settings.PROCESSED_DIR, settings.PLOTS_DIR, settings.ARTIFACTS_DIR]:
        Path(dir_path).mkdir(parents=True, exist_ok=True)

    logger.info("--- All Glance services initialized ---")


# ── Accessor Functions ──
def get_llm_service() -> LLMService:
    return _llm_service

def get_metadata_service() -> MetadataService:
    return _metadata_service

def get_schema_linker() -> SchemaLinker:
    return _schema_linker

def get_prompt_manager() -> PromptManager:
    return _prompt_manager

def get_text2sql_agent() -> Text2SQLAgent:
    return _text2sql_agent

def get_evaluation_service() -> EvaluationService:
    return _evaluation_service

def get_dev_tables_data():
    return _dev_tables_data

def get_summarizer_agent() -> SummarizerAgent:
    return _summarizer_agent

def get_excel_loader_service() -> ExcelLoaderService:
    return _excel_loader_service

def get_md_converter_service() -> MarkdownConverterService:
    return _md_converter_service

def get_report_generator_agent() -> ReportGeneratorAgent:
    return _report_generator_agent

def get_data_insights_graph():
    return _data_insights_graph

def get_predictive_modeling_graph():
    return _predictive_modeling_graph

def get_orchestrator() -> NL2DashOrchestrator:
    return _orchestrator
