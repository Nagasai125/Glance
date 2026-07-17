"""
NL2Dash — Centralized configuration management.
Merges BIRD-Bench and PRISM settings into a unified config.
"""
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    # --- BIRD-Bench Paths ---
    DATABASES_PATH: str = "bird/data_minidev/MINIDEV/dev_databases"
    DEV_TABLES_PATH: str = "bird/data_minidev/MINIDEV/dev_tables.json"
    DEV_DATA_PATH: str = "bird/data_minidev/MINIDEV/mini_dev_sqlite.json"
    TRAIN_DATA_PATH: str = "bird/train/train.json"
    METADATA_CACHE_PATH: str = "metadata_cache"
    CHROMA_DB_PATH: str = "./chroma_db"

    # --- PRISM Data Paths ---
    DATA_DIR: str = "./data"
    PROCESSED_DIR: str = "./data/processed"
    PLOTS_DIR: str = "./data/plots"
    ARTIFACTS_DIR: str = "./data/artifacts"

    # --- LLM Provider (unified) ---
    MODEL_PROVIDER: str = "gemini"
    MODEL_NAME: str = "gemini-2.5-flash-preview-05-20"
    GOOGLE_API_KEY: Optional[str] = None
    OPENAI_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None
    ANTHROPIC_API_KEY: Optional[str] = None
    TAVILY_API_KEY: Optional[str] = None

    # --- Evaluation ---
    RUN_FULL_EVALUATION: bool = False
    SAMPLES_PER_DIFFICULTY: int = 1

    # --- Application ---
    APP_API_KEY: str = Field(default="nl2dash-dev-key-2024", description="API key for securing endpoints")
    LOG_LEVEL: str = "INFO"
    CORS_ORIGINS: str = "http://localhost:5173,http://localhost:3000"
    MAX_CORRECTION_ATTEMPTS: int = 2

    @property
    def databases_path(self) -> Path:
        return Path(self.DATABASES_PATH)

    @property
    def dev_tables_path(self) -> Path:
        return Path(self.DEV_TABLES_PATH)

    @property
    def dev_data_path(self) -> Path:
        return Path(self.DEV_DATA_PATH)

    @property
    def train_data_path(self) -> Path:
        return Path(self.TRAIN_DATA_PATH)

    @property
    def metadata_cache_path(self) -> Path:
        p = Path(self.METADATA_CACHE_PATH)
        p.mkdir(exist_ok=True)
        return p

    @property
    def data_dir(self) -> Path:
        return Path(self.DATA_DIR)

    @property
    def processed_dir(self) -> Path:
        return Path(self.PROCESSED_DIR)

    @property
    def plots_dir(self) -> Path:
        return Path(self.PLOTS_DIR)

    @property
    def artifacts_dir(self) -> Path:
        return Path(self.ARTIFACTS_DIR)

    def get_active_api_key(self) -> str:
        provider = self.MODEL_PROVIDER.lower()
        key_map = {
            "gemini": self.GOOGLE_API_KEY,
            "openai": self.OPENAI_API_KEY,
            "groq": self.GROQ_API_KEY,
            "anthropic": self.ANTHROPIC_API_KEY,
        }
        key = key_map.get(provider)
        if not key:
            raise ValueError(f"API key not set for provider '{provider}'")
        return key

    def get_api_key_for_provider(self, provider: str) -> Optional[str]:
        key_map = {
            "gemini": self.GOOGLE_API_KEY,
            "openai": self.OPENAI_API_KEY,
            "groq": self.GROQ_API_KEY,
            "anthropic": self.ANTHROPIC_API_KEY,
        }
        return key_map.get(provider.lower())

    def set_api_key_for_provider(self, provider: str, api_key: str):
        provider = provider.lower()
        if provider == "openai":
            self.OPENAI_API_KEY = api_key
        elif provider == "gemini":
            self.GOOGLE_API_KEY = api_key
        elif provider == "groq":
            self.GROQ_API_KEY = api_key
        elif provider == "anthropic":
            self.ANTHROPIC_API_KEY = api_key

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()
