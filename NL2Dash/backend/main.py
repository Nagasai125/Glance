"""
NL2Dash — Unified FastAPI application.
Merges BIRD-Bench Text-to-SQL + PRISM Data Insights + NL2Dash Orchestrator.
"""
import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from backend.config import settings
from backend.dependencies import initialize_services
from backend.routers import schema, query, evaluation, config_routes, logs, insights, modeling, orchestrator, dashboard_static

def setup_logging():
    log_level = getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO)
    logger = logging.getLogger("NL2Dash")
    logger.setLevel(logging.DEBUG)

    if logger.hasHandlers():
        logger.handlers.clear()

    file_handler = logging.FileHandler("nl2dash.log", mode='a', encoding='utf-8')
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(log_level)
    console_handler.setFormatter(logging.Formatter('%(levelname)s: %(message)s'))
    logger.addHandler(console_handler)

    # Also configure Text2SQL logger
    t2s_logger = logging.getLogger("Text2SQL")
    t2s_logger.setLevel(logging.DEBUG)
    t2s_logger.addHandler(file_handler)
    t2s_logger.addHandler(console_handler)

    return logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize services on startup, cleanup on shutdown."""
    logger = setup_logging()
    logger.info("Starting Glance — Unified Dashboard Platform...")
    initialize_services()
    logger.info("Glance ready.")
    yield
    logger.info("Shutting down Glance.")


app = FastAPI(
    title="Glance",
    description="Natural Language to Dashboard — Unified BIRD-Bench + PRISM Platform. "
                "Convert natural language queries into interactive dashboards powered by "
                "Text-to-SQL, data insights, and predictive modeling.",
    version="1.0.0",
    lifespan=lifespan,
)

# ── CORS ──
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ── Static Files ──
data_dir = Path(settings.DATA_DIR)
data_dir.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(data_dir)), name="static")

# ── BIRD-Bench Routers ──
app.include_router(schema.router)
app.include_router(query.router)
app.include_router(evaluation.router)
app.include_router(config_routes.router)
app.include_router(logs.router)

# ── PRISM Routers ──
app.include_router(insights.router)
app.include_router(modeling.router)

# ── NL2Dash Orchestrator ──
app.include_router(orchestrator.router)
app.include_router(dashboard_static.router)


@app.get("/api/health")
async def health_check():
    return {
        "status": "healthy",
        "service": "Glance",
        "provider": settings.MODEL_PROVIDER,
        "model": settings.MODEL_NAME,
        "features": ["text2sql", "insights", "modeling", "orchestrator"],
    }
