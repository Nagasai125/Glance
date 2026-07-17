"""
Configuration API: manage LLM provider settings and fetch available models.
Settings are persisted to the .env file so they survive server restarts.
"""
import re
from pathlib import Path
from fastapi import APIRouter, Depends

from backend.config import settings
from backend.security import verify_api_key
from backend.models.schemas import LLMConfigRequest, LLMConfigResponse
from backend.dependencies import get_llm_service
from backend.services.model_fetcher import ModelFetcher

router = APIRouter(prefix="/api/config", tags=["Configuration"])

SUPPORTED_PROVIDERS = ["openai", "gemini", "groq", "anthropic"]

_ENV_FILE = Path(__file__).resolve().parent.parent.parent / ".env"


def _persist_to_env(key: str, value: str):
    """Write or update a KEY=VALUE pair in the .env file."""
    env_path = _ENV_FILE
    if not env_path.exists():
        env_path.write_text(f'{key}="{value}"\n', encoding="utf-8")
        return
    content = env_path.read_text(encoding="utf-8")
    pattern = re.compile(rf'^{re.escape(key)}\s*=.*$', re.MULTILINE)
    new_line = f'{key}="{value}"'
    if pattern.search(content):
        content = pattern.sub(new_line, content)
    else:
        content = content.rstrip("\n") + "\n" + new_line + "\n"
    env_path.write_text(content, encoding="utf-8")


@router.get("/", response_model=LLMConfigResponse)
async def get_config(api_key: str = Depends(verify_api_key)):
    return LLMConfigResponse(
        provider=settings.MODEL_PROVIDER,
        model_name=settings.MODEL_NAME,
        api_key_set=bool(settings.get_api_key_for_provider(settings.MODEL_PROVIDER)),
    )


@router.get("/providers")
async def get_providers(api_key: str = Depends(verify_api_key)):
    return {
        "providers": [
            {
                "id": p, "name": p.capitalize(),
                "api_key_set": bool(settings.get_api_key_for_provider(p)),
                "active": p == settings.MODEL_PROVIDER,
            }
            for p in SUPPORTED_PROVIDERS
        ]
    }


@router.get("/models/{provider}")
async def get_models(provider: str, api_key: str = Depends(verify_api_key)):
    if provider.lower() not in SUPPORTED_PROVIDERS:
        return {"provider": provider, "models": [], "error": f"Unsupported provider: {provider}"}
    stored_key = settings.get_api_key_for_provider(provider)
    models = ModelFetcher.get_models(provider.lower(), api_key=stored_key)
    return {"provider": provider, "models": models, "api_key_set": bool(stored_key)}


@router.put("/")
async def update_config(request: LLMConfigRequest, api_key: str = Depends(verify_api_key)):
    llm_service = get_llm_service()
    new_provider = request.provider.lower()
    new_model = request.model_name
    settings.MODEL_PROVIDER = new_provider
    settings.MODEL_NAME = new_model
    if request.api_key:
        settings.set_api_key_for_provider(request.provider, request.api_key)
    api_key_to_use = settings.get_active_api_key()
    llm_service.reconfigure(settings.MODEL_PROVIDER, settings.MODEL_NAME, api_key_to_use)
    _persist_to_env("MODEL_PROVIDER", new_provider)
    _persist_to_env("MODEL_NAME", new_model)
    if request.api_key:
        key_env_map = {"openai": "OPENAI_API_KEY", "gemini": "GOOGLE_API_KEY", "groq": "GROQ_API_KEY", "anthropic": "ANTHROPIC_API_KEY"}
        env_key_name = key_env_map.get(new_provider)
        if env_key_name:
            _persist_to_env(env_key_name, request.api_key)
    return {"message": "Configuration updated and saved", "provider": settings.MODEL_PROVIDER, "model_name": settings.MODEL_NAME}


@router.post("/test-connection")
async def test_connection(api_key: str = Depends(verify_api_key)):
    llm_service = get_llm_service()
    return llm_service.test_connection()
