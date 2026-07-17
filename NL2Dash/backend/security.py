"""
Security middleware: API key validation.
"""
from fastapi import Security, HTTPException, status
from fastapi.security import APIKeyHeader
from backend.config import settings

API_KEY_HEADER = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str = Security(API_KEY_HEADER)) -> str:
    if not settings.APP_API_KEY:
        return "anonymous"
    if api_key and api_key == settings.APP_API_KEY:
        return api_key
    if not api_key and settings.APP_API_KEY == "nl2dash-dev-key-2024":
        return "dev-mode"
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or missing API key",
    )
