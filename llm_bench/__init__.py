"""
llm_bench — Personal LLM Benchmark Tool

Compare multiple LLMs from different providers and routers
(OpenAI, Anthropic, Google, OpenRouter, HuggingFace, NVIDIA NIM, Groq, Together, etc.)
against your own prompt sets.

Usage:
    llm_bench --prompts prompts.json --models gpt-4o claude-sonnet-4
    llm_bench --use-builtin --all-models --report report.md
    llm_bench --prompts prompts.json --router openrouter --models openrouter/gpt-4o
"""

__version__ = "0.2.0"
