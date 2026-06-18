"""Abstract base class and built-in provider implementations.

Provider naming conventions (for --models):
  OpenAI:       gpt-4o, gpt-4o-mini, gpt-4-turbo
  Anthropic:    claude-sonnet-4-20250514, claude-3-haiku-20240307
  Google:       gemini/gemini-2.0-flash-001, gemini/gemini-1.5-pro
  OpenRouter:   openrouter/openai/gpt-4o, openrouter/anthropic/claude-sonnet-4
  HuggingFace:  huggingface/Qwen/Qwen2.5-72B-Instruct
  Groq:         groq/llama3-70b-8192, groq/mixtral-8x7b-32768
  Together:     together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo
  DeepSeek:     deepseek/deepseek-chat
  Mistral:      mistral/mistral-large-latest
  NVIDIA NIM:   nim/meta/llama-3.1-70b-instruct  (custom prefix)
"""

import os
import time
import json
from abc import ABC, abstractmethod
from typing import Any
from urllib.request import Request, urlopen
from urllib.error import URLError

from llm_bench.models import ModelResponse


# ---------------------------------------------------------------------------
# Abstract provider
# ---------------------------------------------------------------------------

class BaseProvider(ABC):
    """Abstract LLM provider."""

    def __init__(self, model: str):
        self.model = model

    @abstractmethod
    def complete(self, prompt: str, **kwargs) -> dict:
        ...

    @property
    def provider_name(self) -> str:
        return type(self).__name__.replace("Provider", "").lower()


# ---------------------------------------------------------------------------
# LiteLLM provider (primary — supports 100+ models)
# ---------------------------------------------------------------------------

class LiteLLMProvider(BaseProvider):
    """Multi-provider via LiteLLM. Supports OpenAI, Anthropic, Google,
    OpenRouter, HuggingFace, Groq, Together, DeepSeek, Mistral, and more.

    Model naming follows LiteLLM convention:
      openrouter/anthropic/claude-sonnet-4
      huggingface/Qwen/Qwen2.5-72B-Instruct
      groq/llama3-70b-8192
    """

    def __init__(self, model: str, temperature: float = 0.0, max_tokens: int = 4096):
        super().__init__(model)
        self.temperature = temperature
        self.max_tokens = max_tokens
        self._check_deps()

    def _check_deps(self):
        try:
            import litellm  # noqa
        except ImportError:
            raise ImportError(
                "litellm is required. Install: pip install litellm"
            )

    @property
    def provider_name(self) -> str:
        if self.model.startswith("openrouter/"):
            return "openrouter"
        if self.model.startswith("huggingface/"):
            return "huggingface"
        if self.model.startswith("groq/"):
            return "groq"
        if self.model.startswith("together_ai/"):
            return "together"
        if self.model.startswith("deepseek/"):
            return "deepseek"
        if self.model.startswith("mistral/"):
            return "mistral"
        if self.model.startswith("gemini/"):
            return "google"
        if self.model.startswith("claude"):
            return "anthropic"
        if self.model.startswith("gpt") or self.model.startswith("o1") or self.model.startswith("o3"):
            return "openai"
        return "litellm"

    def complete(self, prompt: str, **kwargs) -> dict:
        import litellm
        from litellm import completion

        start = time.perf_counter()
        try:
            resp = completion(
                model=self.model,
                messages=[{"role": "user", "content": prompt}],
                temperature=kwargs.get("temperature", self.temperature),
                max_tokens=kwargs.get("max_tokens", self.max_tokens),
            )
            latency = (time.perf_counter() - start) * 1000

            content = resp.choices[0].message.content or ""
            usage = getattr(resp, "usage", None)
            input_tokens = usage.prompt_tokens if usage else 0
            output_tokens = usage.completion_tokens if usage else 0

            try:
                cost = litellm.completion_cost(completion_response=resp)
            except Exception:
                cost = 0.0

            return {
                "content": content,
                "latency_ms": round(latency, 1),
                "input_tokens": input_tokens,
                "output_tokens": output_tokens,
                "cost": round(cost, 6),
            }

        except Exception as e:
            latency = (time.perf_counter() - start) * 1000
            return {
                "content": "",
                "latency_ms": round(latency, 1),
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0,
                "error": str(e),
            }


# ---------------------------------------------------------------------------
# NVIDIA NIM provider (OpenAI-compatible API)
# ---------------------------------------------------------------------------

class NIMProvider(BaseProvider):
    """NVIDIA NIM — OpenAI-compatible API at api.build.nvidia.com.

    Model names:  nim/meta/llama-3.1-70b-instruct
                  nim/meta/llama-3.1-8b-instruct
                  nim/nvidia/llama-3.1-nemotron-70b-instruct
    """

    BASE_URL = "https://api.build.nvidia.com/v1"

    def __init__(self, model: str, temperature: float = 0.0, max_tokens: int = 4096):
        # Strip nim/ prefix for actual model ID
        self.nim_model = model.removeprefix("nim/")
        super().__init__(model)
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.api_key = os.environ.get("NVIDIA_NIM_API_KEY") or os.environ.get("NIM_API_KEY") or ""

    @property
    def provider_name(self) -> str:
        return "nim"

    def complete(self, prompt: str, **kwargs) -> dict:
        import requests

        start = time.perf_counter()
        try:
            resp = requests.post(
                f"{self.BASE_URL}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.nim_model,
                    "messages": [{"role": "user", "content": prompt}],
                    "temperature": kwargs.get("temperature", self.temperature),
                    "max_tokens": kwargs.get("max_tokens", self.max_tokens),
                },
                timeout=120,
            )
            latency = (time.perf_counter() - start) * 1000

            if resp.status_code != 200:
                return {
                    "content": "",
                    "latency_ms": round(latency, 1),
                    "input_tokens": 0,
                    "output_tokens": 0,
                    "cost": 0.0,
                    "error": f"NIM API error {resp.status_code}: {resp.text[:200]}",
                }

            data = resp.json()
            content = data["choices"][0]["message"]["content"]
            usage = data.get("usage", {})
            return {
                "content": content,
                "latency_ms": round(latency, 1),
                "input_tokens": usage.get("prompt_tokens", 0),
                "output_tokens": usage.get("completion_tokens", 0),
                "cost": 0.0,  # NIM pricing varies
            }

        except Exception as e:
            latency = (time.perf_counter() - start) * 1000
            return {
                "content": "",
                "latency_ms": round(latency, 1),
                "input_tokens": 0,
                "output_tokens": 0,
                "cost": 0.0,
                "error": str(e),
            }


# ---------------------------------------------------------------------------
# Provider registry
# ---------------------------------------------------------------------------

PROVIDER_REGISTRY: dict[str, type[BaseProvider]] = {
    "litellm": LiteLLMProvider,
    "nim": NIMProvider,
}


def resolve_provider(model: str, temperature: float = 0.0, max_tokens: int = 4096) -> BaseProvider:
    """Resolve the correct provider for a given model string."""
    if model.startswith("nim/"):
        return NIMProvider(model, temperature=temperature, max_tokens=max_tokens)
    # Default: use LiteLLM (handles everything else)
    return LiteLLMProvider(model, temperature=temperature, max_tokens=max_tokens)


def get_model_provider_name(model: str) -> str:
    """Extract human-readable provider name from model string."""
    if model.startswith("nim/"):
        return "NVIDIA NIM"
    if model.startswith("openrouter/"):
        return "OpenRouter"
    if model.startswith("huggingface/"):
        return "HuggingFace"
    if model.startswith("groq/"):
        return "Groq"
    if model.startswith("together_ai/"):
        return "Together AI"
    if model.startswith("deepseek/"):
        return "DeepSeek"
    if model.startswith("mistral/"):
        return "Mistral"
    if model.startswith("gemini/"):
        return "Google"
    if model.startswith("claude"):
        return "Anthropic"
    if model.startswith("gpt") or model.startswith("o1") or model.startswith("o3"):
        return "OpenAI"
    return "LiteLLM"
