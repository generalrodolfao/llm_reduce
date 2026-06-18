"""LLM Personal Benchmark CLI — compare models from any provider/router."""

import argparse
import json
import sys
from pathlib import Path

from llm_bench import __version__
from llm_bench.models import Prompt
from llm_bench.runner import BenchmarkRunner
from llm_bench.scorers import LLMJudgeScorer, ReferenceScorer, KeywordScorer
from llm_bench.reporters import MarkdownReporter, CSVReporter
from llm_bench.config import print_key_status, resolve_api_key
from llm_bench.prompts import BUILTIN_PROMPTS, BENCHMARK_PROMPTS


def load_prompts(path: str) -> list[Prompt]:
    with open(path) as f:
        data = json.load(f)
    return [Prompt(**item) for item in data]


def print_results_table(results):
    """Print a formatted results table to terminal."""
    try:
        from rich.console import Console
        from rich.table import Table

        console = Console()
        table = Table(title="LLM Benchmark Results", title_style="bold purple")
        table.add_column("Model", style="cyan")
        table.add_column("Provider", style="yellow")
        table.add_column("Avg Score", justify="right")
        table.add_column("Pass Rate", justify="right")
        table.add_column("Latency", justify="right")
        table.add_column("Total Cost", justify="right")
        table.add_column("Cost/Pass", justify="right")

        for r in sorted(results, key=lambda x: x.avg_score, reverse=True):
            cp = f"${r.cost_per_pass:.4f}" if r.cost_per_pass != float("inf") else "∞"
            table.add_row(r.model, r.provider, f"{r.avg_score:.0%}", f"{r.pass_rate:.0%}", f"{r.avg_latency_ms}ms", f"${r.total_cost:.4f}", cp)
        console.print(table)

    except ImportError:
        print(f"\n{'Model':<40} {'Provider':<15} {'Score':<8} {'Pass':<8} {'Latency':<10} {'Cost':<12} {'Cost/Pass':<10}")
        print("-" * 103)
        for r in sorted(results, key=lambda x: x.avg_score, reverse=True):
            cp = f"${r.cost_per_pass:.4f}" if r.cost_per_pass != float("inf") else "∞"
            print(f"{r.model:<40} {r.provider:<15} {r.avg_score:.0%:<8} {r.pass_rate:.0%:<8} {r.avg_latency_ms:<6}ms ${r.total_cost:<8.4f} {cp}")


def print_provider_help():
    """Print supported provider/model naming guide."""
    guide = """
╔══════════════════════════════════════════════════════════════════════════════╗
║                     LLM Provider / Router Model Naming                      ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  OpenAI        gpt-4o, gpt-4o-mini, gpt-4-turbo, o1, o3-mini               ║
║  Anthropic     claude-sonnet-4-20250514, claude-3-haiku-20240307           ║
║  Google        gemini/gemini-2.0-flash-001, gemini/gemini-1.5-pro          ║
║                                                                              ║
║  Routers/Gateways:                                                          ║
║  OpenRouter    openrouter/openai/gpt-4o                                     ║
║                openrouter/anthropic/claude-sonnet-4                          ║
║                openrouter/google/gemini-2.0-flash-001                        ║
║                openrouter/meta-llama/llama-3.3-70b-instruct                  ║
║                                                                              ║
║  HuggingFace   huggingface/Qwen/Qwen2.5-72B-Instruct                        ║
║                huggingface/meta-llama/Llama-3.3-70B-Instruct                 ║
║                                                                              ║
║  Groq          groq/llama3-70b-8192, groq/mixtral-8x7b-32768                ║
║                groq/llama-3.3-70b-versatile, groq/deepseek-r1-distill-llama-70b ║
║                                                                              ║
║  Together AI   together_ai/meta-llama/Llama-3.3-70B-Instruct-Turbo          ║
║                                                                              ║
║  DeepSeek      deepseek/deepseek-chat                                        ║
║  Mistral       mistral/mistral-large-latest                                  ║
║  Cohere        cohere/command-r-plus                                         ║
║                                                                              ║
║  NVIDIA NIM    nim/meta/llama-3.1-70b-instruct (native API)                 ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  Set API keys via environment variables or .env file:                       ║
║    OPENAI_API_KEY, ANTHROPIC_API_KEY, GEMINI_API_KEY                        ║
║    OPENROUTER_API_KEY, HF_API_KEY, GROQ_API_KEY                             ║
║    NVIDIA_NIM_API_KEY, TOGETHER_API_KEY, DEEPSEEK_API_KEY                   ║
╚══════════════════════════════════════════════════════════════════════════════╝
"""
    print(guide)


def main():
    parser = argparse.ArgumentParser(
        description="LLM Personal Benchmark — compare models from any provider or router",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  llm_bench --use-builtin --models gpt-4o-mini claude-3-haiku-20240307
  llm_bench --prompts prompts.json --models gpt-4o claude-sonnet-4
  llm_bench --prompts prompts.json --models openrouter/anthropic/claude-sonnet-4
  llm_bench --prompts prompts.json --models groq/llama3-70b-8192
  llm_bench --prompts prompts.json --models nim/meta/llama-3.1-70b-instruct
  llm_bench --benchmark --all-models --report report.md
  llm_bench --check-keys
  llm_bench --provider-help
        """,
    )

    # Prompt sources
    src = parser.add_argument_group("Prompt sources")
    src.add_argument("--prompts", "-p", help="JSON file with prompts (see --example-prompts)")
    src.add_argument("--use-builtin", action="store_true", help="Use built-in prompts (8 prompts in Portuguese)")
    src.add_argument("--benchmark", action="store_true", help="Use built-in benchmark prompts (8 prompts in English)")
    src.add_argument("--example-prompts", action="store_true", help="Generate prompts.json template")

    # Model selection
    mod = parser.add_argument_group("Model selection")
    mod.add_argument("--models", "-m", nargs="+", default=[], help="Model names to compare")
    mod.add_argument("--all-models", action="store_true", help="Run on a predefined set of popular models")
    mod.add_argument("--provider-help", action="store_true", help="Show model naming guide for all providers")

    # Configuration
    cfg = parser.add_argument_group("Configuration")
    cfg.add_argument("--judge", "-j", default="gpt-4o-mini", help="Judge model (default: gpt-4o-mini)")
    cfg.add_argument("--reference", action="store_true", help="Use reference answers for scoring")
    cfg.add_argument("--keyword", action="store_true", help="Use keyword scoring (no LLM judge needed)")
    cfg.add_argument("--temperature", type=float, default=0.0, help="Model temperature (default: 0.0)")
    cfg.add_argument("--max-tokens", type=int, default=4096, help="Max output tokens (default: 4096)")
    cfg.add_argument("--retries", type=int, default=2, help="Max retries per call (default: 2)")
    cfg.add_argument("--yes", "-y", action="store_true", help="Skip confirmation prompts")

    # Output
    out = parser.add_argument_group("Output")
    out.add_argument("--output", "-o", default="./benchmark_results", help="Output directory (default: ./benchmark_results)")
    out.add_argument("--format", "-f", choices=["markdown", "csv", "both"], default="both", help="Report format")
    out.add_argument("--report", type=str, help="Path for report file (e.g. report.md)")
    out.add_argument("--quiet", "-q", action="store_true", help="Suppress per-call output")

    # Utilities
    utl = parser.add_argument_group("Utilities")
    utl.add_argument("--check-keys", action="store_true", help="Check which API keys are configured")
    utl.add_argument("--version", action="store_true", help="Show version")

    args = parser.parse_args()

    if args.version:
        print(f"llm_bench v{__version__}")
        return

    if args.check_keys:
        print_key_status()
        return

    if args.provider_help:
        print_provider_help()
        return

    if args.example_prompts:
        example = [
            {"id": "ex-1", "content": "Explique o que é uma árvore binária de busca.", "category": "coding", "difficulty": "easy"},
            {"id": "ex-2", "content": "Escreva uma função que valide se uma string é palíndromo.", "category": "coding", "difficulty": "medium", "expected_hint": "ignorar espaços e maiúsculas"},
            {"id": "ex-3", "content": "Resuma o artigo 'Attention Is All You Need' em 3 frases.", "category": "summarization", "difficulty": "hard"},
        ]
        with open("prompts.json", "w") as f:
            json.dump(example, f, indent=2)
        print("✅ prompts.json created — edit with your own prompts")
        return

    # Determine prompt set
    prompts = None
    if args.prompts:
        prompts = load_prompts(args.prompts)
    elif args.use_builtin:
        prompts = BUILTIN_PROMPTS
    elif args.benchmark:
        prompts = BENCHMARK_PROMPTS
    else:
        parser.print_help()
        print("\nProvide --prompts <file.json>, --use-builtin, or --benchmark to run.")
        return

    # Determine models
    models = args.models
    if args.all_models:
        models = [
            "gpt-4o-mini", "gpt-4o",
            "claude-3-haiku-20240307", "claude-3-5-sonnet-20241022",
            "gemini/gemini-2.0-flash-001",
        ]
    if not models:
        print("Specify --models or --all-models")
        return

    # Scorer selection
    if args.keyword:
        scorer = KeywordScorer()
        print("Using keyword scoring (no LLM judge required)")
    elif args.reference:
        scorer = ReferenceScorer(judge_model=args.judge)
        print(f"Using reference scoring with judge: {args.judge}")
    else:
        scorer = LLMJudgeScorer(judge_model=args.judge)
        print(f"Using LLM-as-judge scoring with: {args.judge}")

    # Check API keys
    missing = []
    for m in models:
        if m.startswith("nim/"):
            if not resolve_api_key("nim"):
                missing.append(f"NVIDIA NIM (NVIDIA_NIM_API_KEY) for {m}")
        elif m.startswith("openrouter/"):
            if not resolve_api_key("openrouter"):
                missing.append(f"OpenRouter (OPENROUTER_API_KEY) for {m}")
        elif m.startswith("huggingface/"):
            if not resolve_api_key("huggingface"):
                missing.append(f"HuggingFace (HF_API_KEY) for {m}")
        elif m.startswith("groq/"):
            if not resolve_api_key("groq"):
                missing.append(f"Groq (GROQ_API_KEY) for {m}")
        elif m.startswith("together_ai/"):
            if not resolve_api_key("together"):
                missing.append(f"Together AI (TOGETHER_API_KEY) for {m}")
        elif m.startswith("deepseek/"):
            if not resolve_api_key("deepseek"):
                missing.append(f"DeepSeek (DEEPSEEK_API_KEY) for {m}")
        elif m.startswith("mistral/"):
            if not resolve_api_key("mistral"):
                missing.append(f"Mistral (MISTRAL_API_KEY) for {m}")
        elif m.startswith("claude"):
            if not resolve_api_key("anthropic"):
                missing.append(f"Anthropic (ANTHROPIC_API_KEY) for {m}")
        elif m.startswith("gemini/"):
            if not resolve_api_key("google"):
                missing.append(f"Google (GEMINI_API_KEY) for {m}")
        elif m.startswith("gpt") or m.startswith("o1") or m.startswith("o3"):
            if not resolve_api_key("openai"):
                missing.append(f"OpenAI (OPENAI_API_KEY) for {m}")

    if missing:
        print("\n⚠️  Missing API keys:")
        for msg in missing:
            print(f"   • {msg}")
        print("   Set them as environment variables or in a .env file.\n")
        if not args.yes:
            try:
                proceed = input("Continue anyway? [Y/n]: ").strip().lower() or "y"
            except (EOFError, OSError):
                proceed = "y"
            if proceed == "n":
                return

    # Run benchmark
    runner = BenchmarkRunner(
        prompts=prompts,
        models=models,
        scorer=scorer,
        output_dir=args.output,
        max_retries=args.retries,
        temperature=args.temperature,
        max_tokens=args.max_tokens,
        quiet=args.quiet,
    )
    results = runner.run()

    # Print results
    print_results_table(results)

    # Save reports
    out_dir = Path(args.output)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.format in ("markdown", "both"):
        reporter = MarkdownReporter()
        report = reporter.generate(results, prompts)
        path = args.report or str(out_dir / "benchmark_report.md")
        with open(path, "w") as f:
            f.write(report)
        print(f"📄 Report saved: {path}")

    if args.format in ("csv", "both"):
        reporter = CSVReporter()
        report = reporter.generate(results, prompts)
        path = out_dir / "benchmark_report.csv"
        with open(path, "w") as f:
            f.write(report)
        print(f"📄 Report saved: {path}")

    # Raw JSON
    raw_path = runner.save_results(results, prompts)
    print(f"📄 Raw data: {raw_path}")

    # Print winner
    if results:
        best = max(results, key=lambda x: x.avg_score)
        cheapest = min(results, key=lambda x: x.total_cost)
        print(f"\n🏆 Best quality: {best.model} ({best.avg_score:.0%})")
        print(f"💰 Cheapest: {cheapest.model} (${cheapest.total_cost:.4f} total)")


if __name__ == "__main__":
    main()
