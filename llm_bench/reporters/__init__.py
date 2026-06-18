"""Report generators for benchmark results."""

import time
import csv
import io
from abc import ABC, abstractmethod

from llm_bench.models import BenchmarkResult, Prompt


class BaseReporter(ABC):
    """Abstract report generator."""

    @abstractmethod
    def generate(self, results: list[BenchmarkResult], prompts: list[Prompt]) -> str:
        ...


class MarkdownReporter(BaseReporter):
    """Generates a detailed Markdown report."""

    def generate(self, results: list[BenchmarkResult], prompts: list[Prompt]) -> str:
        lines = ["# LLM Benchmark Report\n"]
        lines.append(f"**Date:** {time.strftime('%Y-%m-%d %H:%M')}  \n")
        lines.append(f"**Models tested:** {', '.join(f'{r.model} ({r.provider})' for r in results)}  \n")
        lines.append(f"**Prompts:** {len(prompts)}\n---\n")

        # Summary table
        lines.append("## Summary\n")
        header = "| Model | Provider | Avg Score | Pass Rate | Avg Latency (ms) | Total Cost | Cost/Pass |"
        sep = "|---|---|---|---|---|---|---|"
        rows = []
        for r in sorted(results, key=lambda x: x.avg_score, reverse=True):
            cp = f"${r.cost_per_pass:.4f}" if r.cost_per_pass != float("inf") else "∞"
            rows.append(f"| {r.model} | {r.provider} | {r.avg_score:.0%} | {r.pass_rate:.0%} | {r.avg_latency_ms} | ${r.total_cost:.4f} | {cp} |")
        lines.append(header + "\n" + sep + "\n" + "\n".join(rows) + "\n\n---\n")

        # Per-prompt detail
        for prompt in prompts:
            lines.append(f"## {prompt.id}: {prompt.category} ({prompt.difficulty})\n")
            lines.append(f"> {prompt.content}\n")
            lines.append("| Model | Score | Pass | Latency | Tokens | Cost | Reasoning |\n")
            lines.append("|---|---|---|---|---|---|---|\n")
            for result in sorted(results, key=lambda x: x.avg_score, reverse=True):
                resp = next((r for r in result.responses if r.prompt_id == prompt.id), None)
                score = next((s for s in result.scores if s.prompt_id == prompt.id), None)
                if resp:
                    sc = f"{score.score:.0%}" if score else "N/A"
                    pas = "✅" if score and score.passed else "❌"
                    err = resp.error or ""
                    reas = (score.reasoning[:60] + "...") if score and len(score.reasoning) > 60 else (score.reasoning if score else "")
                    tokens = f"{resp.input_tokens}→{resp.output_tokens}"
                    lines.append(f"| {result.model} | {sc} | {pas} | {resp.latency_ms}ms | {tokens} | ${resp.cost:.6f} | {reas} |\n")
                    if err:
                        lines.append(f"  ⚠️ Error: {err}\n")
            lines.append("\n---\n")

        return "\n".join(lines)


class CSVReporter(BaseReporter):
    """Exports per-prompt results as CSV."""

    def generate(self, results: list[BenchmarkResult], prompts: list[Prompt]) -> str:
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow([
            "prompt_id", "category", "difficulty", "model", "provider",
            "score", "passed", "latency_ms", "input_tokens", "output_tokens",
            "cost", "error", "judge_reasoning",
        ])
        for r in results:
            for s in r.scores:
                resp = next((x for x in r.responses if x.prompt_id == s.prompt_id), None)
                prompt = next((p for p in prompts if p.id == s.prompt_id), None)
                writer.writerow([
                    s.prompt_id,
                    prompt.category if prompt else "",
                    prompt.difficulty if prompt else "",
                    s.model,
                    r.provider,
                    f"{s.score:.4f}",
                    "1" if s.passed else "0",
                    str(resp.latency_ms) if resp else "",
                    str(resp.input_tokens) if resp else "",
                    str(resp.output_tokens) if resp else "",
                    str(resp.cost) if resp else "",
                    resp.error or "",
                    s.reasoning,
                ])
        return output.getvalue()
