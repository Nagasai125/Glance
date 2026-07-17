"""
Dynamic model fetcher for all LLM providers.
Fetches available models from OpenAI, Gemini, Groq, and Anthropic APIs.
"""
import logging
from typing import List, Optional

logger = logging.getLogger("Text2SQL")


class ModelFetcher:
    """Fetches available models from each LLM provider's API."""

    @staticmethod
    def get_models(provider: str, api_key: str = None) -> List[str]:
        if not api_key:
            return []
        try:
            if provider == "openai":
                return ModelFetcher._fetch_openai(api_key)
            elif provider == "gemini":
                return ModelFetcher._fetch_gemini(api_key)
            elif provider == "groq":
                return ModelFetcher._fetch_groq(api_key)
            elif provider == "anthropic":
                return ModelFetcher._fetch_anthropic()
            else:
                return []
        except Exception as e:
            logger.error(f"Error fetching models for {provider}: {e}")
            return []

    @staticmethod
    def _fetch_openai(api_key: str) -> List[str]:
        try:
            from openai import OpenAI
            client = OpenAI(api_key=api_key)
            models = client.models.list()
            chat_models = [
                m.id for m in models
                if m.id.startswith(("gpt-4", "gpt-3.5", "o1", "o3"))
            ]
            return sorted(chat_models, reverse=True)
        except Exception as e:
            logger.error(f"OpenAI Fetch Error: {e}")
            return ["gpt-4o", "gpt-4-turbo", "gpt-4o-mini", "o3-mini"]

    @staticmethod
    def _fetch_gemini(api_key: str) -> List[str]:
        try:
            import google.generativeai as genai
            genai.configure(api_key=api_key)
            models = []
            for m in genai.list_models():
                name = m.name
                if name.startswith("models/"):
                    name = name.replace("models/", "")
                methods = getattr(m, 'supported_generation_methods', [])
                if "generateContent" in methods and "gemini" in name.lower():
                    if "embed" not in name.lower():
                        models.append(name)
            return sorted(list(set(models)), reverse=True)
        except Exception as e:
            logger.error(f"Gemini Fetch Error: {e}")
            return ["gemini-2.5-pro", "gemini-2.0-flash", "gemini-1.5-pro-latest", "gemini-1.5-flash"]

    @staticmethod
    def _fetch_groq(api_key: str) -> List[str]:
        try:
            from groq import Groq
            client = Groq(api_key=api_key)
            models = client.models.list()
            model_ids = [m.id for m in models.data]
            return sorted(model_ids)
        except ImportError:
            logger.warning("groq package not installed. Install with: pip install groq")
            return ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"]
        except Exception as e:
            logger.error(f"Groq Fetch Error: {e}")
            return ["llama-3.3-70b-versatile", "llama-3.1-8b-instant", "mixtral-8x7b-32768"]

    @staticmethod
    def _fetch_anthropic() -> List[str]:
        return [
            "claude-sonnet-4-20250514",
            "claude-3-5-sonnet-20241022",
            "claude-3-opus-20240229",
            "claude-3-sonnet-20240229",
            "claude-3-haiku-20240307",
        ]
