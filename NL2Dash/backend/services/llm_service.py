"""
Multi-provider LLM client supporting OpenAI, Gemini, Groq, and Anthropic.
Every call is wrapped with a hard per-request timeout (default 90 s).
"""
import logging
import time
import concurrent.futures
from typing import Optional, List

logger = logging.getLogger("Text2SQL")

_REQUEST_TIMEOUT_S = 90


class LLMService:
    """Unified LLM client supporting multiple providers."""

    def __init__(self, provider: str, model_name: str, api_key: str):
        self.provider = provider.lower()
        self.model_name = model_name
        self.api_key = api_key
        self._client = None
        self._initialize()

    def _initialize(self):
        if self.provider == "gemini":
            import google.generativeai as genai
            genai.configure(api_key=self.api_key)
            self._client = genai.GenerativeModel(self.model_name)
        elif self.provider == "openai":
            from openai import OpenAI
            self._client = OpenAI(api_key=self.api_key)
        elif self.provider == "groq":
            try:
                from groq import Groq
                self._client = Groq(api_key=self.api_key)
            except ImportError:
                raise ValueError("groq package not installed. Run: pip install groq")
        elif self.provider == "anthropic":
            try:
                import anthropic
                self._client = anthropic.Anthropic(api_key=self.api_key)
            except ImportError:
                raise ValueError("anthropic package not installed. Run: pip install anthropic")
        else:
            raise ValueError(f"Unsupported provider: {self.provider}.")
        logger.info(f"LLM Service initialized: provider='{self.provider}', model='{self.model_name}'")

    def _raw_generate(self, prompt: str, is_json: bool = False, temperature: float = 0.0) -> str:
        if self.provider == "gemini":
            import google.generativeai as genai
            config_kwargs = {"temperature": temperature}
            if is_json:
                config_kwargs["response_mime_type"] = "application/json"
            config = genai.types.GenerationConfig(**config_kwargs)
            response = self._client.generate_content(prompt, generation_config=config)
            return response.text
        elif self.provider == "openai":
            messages = [{"role": "user", "content": prompt}]
            response_format = {"type": "json_object"} if is_json else {"type": "text"}
            response = self._client.chat.completions.create(
                model=self.model_name, messages=messages,
                temperature=temperature, response_format=response_format,
            )
            return response.choices[0].message.content
        elif self.provider == "groq":
            messages = [{"role": "user", "content": prompt}]
            kwargs = {"model": self.model_name, "messages": messages, "temperature": temperature}
            if is_json:
                kwargs["response_format"] = {"type": "json_object"}
            response = self._client.chat.completions.create(**kwargs)
            return response.choices[0].message.content
        elif self.provider == "anthropic":
            response = self._client.messages.create(
                model=self.model_name, max_tokens=4096,
                messages=[{"role": "user", "content": prompt}],
            )
            return response.content[0].text
        return ""

    def generate(self, prompt: str, is_json: bool = False,
                 temperature: float = 0.0, timeout: int = _REQUEST_TIMEOUT_S) -> str:
        start_time = time.time()
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        try:
            future = executor.submit(self._raw_generate, prompt, is_json, temperature)
            result = future.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            logger.warning(f"LLM call timed out after {timeout}s")
            result = ""
        except Exception as e:
            logger.error(f"LLM API Error ({self.provider}): {e}")
            result = ""
        finally:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except TypeError:
                executor.shutdown(wait=False)
        duration = time.time() - start_time
        logger.debug(f"LLM call completed in {duration:.2f}s ({len(result) if result else 0} chars)")
        return result if result else ""

    def generate_with_system(self, system_prompt: str, user_prompt: str,
                             is_json: bool = False, temperature: float = 0.0) -> str:
        """Generate with a system prompt — used by PRISM agents."""
        if self.provider == "gemini":
            full_prompt = f"{system_prompt}\n\n{user_prompt}"
            return self.generate(full_prompt, is_json=is_json, temperature=temperature)
        elif self.provider in ("openai", "groq"):
            messages = [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
            kwargs = {"model": self.model_name, "messages": messages, "temperature": temperature}
            if is_json:
                kwargs["response_format"] = {"type": "json_object"}
            try:
                response = self._client.chat.completions.create(**kwargs)
                return response.choices[0].message.content or ""
            except Exception as e:
                logger.error(f"LLM API Error ({self.provider}): {e}")
                return ""
        elif self.provider == "anthropic":
            try:
                response = self._client.messages.create(
                    model=self.model_name, max_tokens=4096, system=system_prompt,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                return response.content[0].text
            except Exception as e:
                logger.error(f"LLM API Error ({self.provider}): {e}")
                return ""
        return ""

    def generate_candidates(self, prompt: str, n: int = 3,
                            temperatures: List[float] = None) -> List[str]:
        if temperatures is None:
            temperatures = [0.0, 0.3, 0.7]
        while len(temperatures) < n:
            temperatures.append(round(temperatures[-1] + 0.1, 1))
        temperatures = temperatures[:n]

        OUTER_TIMEOUT = _REQUEST_TIMEOUT_S + 30

        def _single(temp: float) -> Optional[str]:
            try:
                response = self.generate(prompt, is_json=False, temperature=temp)
                return response if response and response.strip() else None
            except Exception as e:
                logger.warning(f"Candidate generation failed (temp={temp}): {e}")
                return None

        candidates: List[str] = []
        executor = concurrent.futures.ThreadPoolExecutor(max_workers=n)
        try:
            future_list = [executor.submit(_single, t) for t in temperatures]
            done, not_done = concurrent.futures.wait(
                future_list, timeout=OUTER_TIMEOUT,
                return_when=concurrent.futures.ALL_COMPLETED,
            )
            for f in done:
                try:
                    result = f.result(timeout=0)
                    if result:
                        candidates.append(result)
                except Exception:
                    pass
        except Exception:
            pass
        finally:
            try:
                executor.shutdown(wait=False, cancel_futures=True)
            except TypeError:
                executor.shutdown(wait=False)

        if not candidates:
            for temp in temperatures:
                result = _single(temp)
                if result:
                    candidates.append(result)
                    break
        return candidates

    def test_connection(self) -> dict:
        try:
            response = self.generate("Say 'OK' if you can hear me.", is_json=False, timeout=30)
            return {"success": bool(response), "response": response[:100],
                    "provider": self.provider, "model": self.model_name}
        except Exception as e:
            return {"success": False, "error": str(e),
                    "provider": self.provider, "model": self.model_name}

    def reconfigure(self, provider: str, model_name: str, api_key: str):
        self.provider = provider.lower()
        self.model_name = model_name
        self.api_key = api_key
        self._initialize()
