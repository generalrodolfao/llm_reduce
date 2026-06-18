"""Centralized API key and configuration management.

Supports loading from:
1. Environment variables
2. .env file in current directory
3. .env file in user home (~/.llm_bench.env)
4. Config JSON file (~/.llm_bench/config.json)
"""

import os
import json
from pathlib import Path

# Load .env at import time
def _load_env():
    for env_path in [Path(".env"), Path.home() / ".llm_bench.env"]:
        if env_path.exists():
            with open(env_path) as f:
                for line in f:
                    line = line.strip()
                    if not line or line.startswith("#") or "=" not in line:
                        continue
                    key, _, value = line.partition("=")
                    key = key.strip()
                    value = value.strip().strip("\"'")
                    if key not in os.environ:
                        os.environ[key] = value

_load_env()

# Default expected env vars per provider
PROVIDER_ENV_KEYS = {
    "openai":       ["OPENAI_API_KEY"],
    "anthropic":    ["ANTHROPIC_API_KEY"],
    "google":       ["GEMINI_API_KEY", "GOOGLE_API_KEY"],
    "openrouter":   ["OPENROUTER_API_KEY"],
    "huggingface":  ["HF_API_KEY", "HUGGINGFACE_API_KEY", "HF_TOKEN"],
    "nim":          ["NVIDIA_NIM_API_KEY", "NIM_API_KEY"],
    "groq":         ["GROQ_API_KEY"],
    "together":     ["TOGETHER_API_KEY"],
    "cohere":       ["COHERE_API_KEY"],
    "mistral":      ["MISTRAL_API_KEY"],
    "deepseek":     ["DEEPSEEK_API_KEY"],
    "azure":        ["AZURE_API_KEY", "AZURE_OPENAI_KEY"],
    "replicate":    ["REPLICATE_API_KEY"],
}


def load_dotenv(path: Path) -> dict[str, str]:
    """Load a .env file and return a dict of key-value pairs."""
    result = {}
    if not path.exists():
        return result
    with open(path) as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key = key.strip()
            value = value.strip().strip("\"'")
            result[key] = value
    return result


def load_config_json(path: Path) -> dict:
    """Load a JSON config file."""
    if not path.exists():
        return {}
    with open(path) as f:
        return json.load(f)


def resolve_api_key(provider: str) -> str | None:
    """Resolve API key for a given provider.

    Priority: inline arg > env var > .env files > config file.
    Returns None if no key found.
    """
    env_keys = PROVIDER_ENV_KEYS.get(provider, [])

    # Check environment first
    for key in env_keys:
        val = os.environ.get(key)
        if val:
            return val

    return None


def check_provider_keys(providers: list[str] | None = None) -> dict[str, str | None]:
    """Check which providers have keys configured.

    Returns dict of {provider_name: bool} indicating key presence.
    """
    if providers is None:
        providers = list(PROVIDER_ENV_KEYS.keys())

    result = {}
    for p in providers:
        keys = PROVIDER_ENV_KEYS.get(p, [])
        found = any(os.environ.get(k) for k in keys)
        result[p] = found
    return result


def get_provider_list() -> list[dict]:
    """Return a human-readable list of supported providers and their key status."""
    status = check_provider_keys()
    providers = [
        {"name": "OpenAI",       "env_var": "OPENAI_API_KEY",            "key_set": status.get("openai", False)},
        {"name": "Anthropic",    "env_var": "ANTHROPIC_API_KEY",         "key_set": status.get("anthropic", False)},
        {"name": "Google Gemini","env_var": "GEMINI_API_KEY",            "key_set": status.get("google", False)},
        {"name": "OpenRouter",   "env_var": "OPENROUTER_API_KEY",        "key_set": status.get("openrouter", False)},
        {"name": "HuggingFace",  "env_var": "HF_API_KEY",                "key_set": status.get("huggingface", False)},
        {"name": "NVIDIA NIM",   "env_var": "NVIDIA_NIM_API_KEY",        "key_set": status.get("nim", False)},
        {"name": "Groq",         "env_var": "GROQ_API_KEY",             "key_set": status.get("groq", False)},
        {"name": "Together AI",  "env_var": "TOGETHER_API_KEY",         "key_set": status.get("together", False)},
        {"name": "DeepSeek",     "env_var": "DEEPSEEK_API_KEY",          "key_set": status.get("deepseek", False)},
        {"name": "Mistral",      "env_var": "MISTRAL_API_KEY",           "key_set": status.get("mistral", False)},
        {"name": "Azure OpenAI", "env_var": "AZURE_API_KEY",             "key_set": status.get("azure", False)},
        {"name": "Replicate",    "env_var": "REPLICATE_API_KEY",         "key_set": status.get("replicate", False)},
    ]
    return providers


def print_key_status():
    """Print which providers have keys configured."""
    from rich.console import Console
    from rich.table import Table

    console = Console()
    table = Table(title="🔑 API Key Status")
    table.add_column("Provider", style="cyan")
    table.add_column("Env Variable", style="yellow")
    table.add_column("Status", justify="center")

    for p in get_provider_list():
        status_icon = "✅ Configured" if p["key_set"] else "❌ Not set"
        status_style = "green" if p["key_set"] else "red"
        table.add_row(p["name"], p["env_var"], f"[{status_style}]{status_icon}[/{status_style}]")

    console.print(table)
