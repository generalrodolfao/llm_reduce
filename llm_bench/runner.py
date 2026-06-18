"""Benchmark orchestrator — runs prompts against models and scores responses."""

import json
import time
from pathlib import Path

from llm_bench.models import Prompt, ModelResponse, BenchmarkResult
from llm_bench.providers import resolve_provider, get_model_provider_name
from llm_bench.scorers import BaseScorer, LLMJudgeScorer


class BenchmarkRunner:
    """Orchestrates prompt execution across models and scoring."""

    def __init__(
        self,
        prompts: list[Prompt],
        models: list[str],
        scorer: BaseScorer | None = None,
        output_dir: str = "./benchmark_results",
        max_retries: int = 2,
        temperature: float = 0.0,
        max_tokens: int = 4096,
        quiet: bool = False,
    ):
        self.prompts = prompts
        self.models = models
        self.scorer = scorer or LLMJudgeScorer()
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.max_retries = max_retries
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.quiet = quiet

    def run(self) -> list[BenchmarkResult]:
        """Execute the full benchmark: call models, score, aggregate."""
        all_responses: list[ModelResponse] = []
        total_calls = len(self.models) * len(self.prompts)

        if not self.quiet:
            print(f"\n{'='*60}")
            print(f"  Running {len(self.models)} models × {len(self.prompts)} prompts = {total_calls} calls")
            print(f"{'='*60}\n")

        for model_idx, model_name in enumerate(self.models, 1):
            provider = resolve_provider(model_name, temperature=self.temperature, max_tokens=self.max_tokens)
            prov_name = get_model_provider_name(model_name)

            if not self.quiet:
                print(f"[{model_idx}/{len(self.models)}] {prov_name}: {model_name}")

            for prompt_idx, prompt in enumerate(self.prompts, 1):
                if not self.quiet:
                    print(f"  └─ [{prompt_idx}/{len(self.prompts)}] {prompt.id}...", end=" ", flush=True)

                response = self._call_with_retry(provider, prompt)
                response.provider = prov_name
                all_responses.append(response)

                if not self.quiet:
                    if response.error:
                        print(f"❌ {response.error[:60]}")
                    else:
                        print(f"✅ {response.latency_ms}ms | {response.input_tokens}→{response.output_tokens} tok | ${response.cost:.6f}")

            if not self.quiet:
                print()

        if not self.quiet:
            print("Scoring responses with judge model...")

        # Group by model
        model_map: dict[str, BenchmarkResult] = {}
        for m in self.models:
            prov = get_model_provider_name(m)
            model_map[m] = BenchmarkResult(model=m, provider=prov)

        for resp in all_responses:
            br = model_map[resp.model]
            br.responses.append(resp)
            if resp.error:
                br.errors += 1
            else:
                prompt_obj = next(p for p in self.prompts if p.id == resp.prompt_id)
                score = self.scorer.score(prompt_obj, resp)
                br.scores.append(score)
                br.avg_score += score.score

        # Finalize aggregates
        for br in model_map.values():
            n = len(br.scores)
            if n > 0:
                br.avg_score = round(br.avg_score / n, 4)
                br.pass_rate = round(sum(1 for s in br.scores if s.passed) / n, 4)
            valid = [r for r in br.responses if not r.error]
            br.avg_latency_ms = round(sum(r.latency_ms for r in valid) / max(len(valid), 1), 1)
            br.total_cost = round(sum(r.cost for r in br.responses), 6)

        return list(model_map.values())

    def _call_with_retry(self, provider, prompt: Prompt) -> ModelResponse:
        for attempt in range(self.max_retries + 1):
            result = provider.complete(prompt.content)
            if "error" not in result or attempt == self.max_retries:
                return ModelResponse(prompt_id=prompt.id, model=provider.model, **result)
            time.sleep(1)
        return ModelResponse(prompt_id=prompt.id, model=provider.model, content="", latency_ms=0, error="Max retries")

    def save_results(self, results: list[BenchmarkResult], prompts: list[Prompt]):
        """Save raw JSON results."""
        raw = []
        for r in results:
            for s in r.scores:
                resp = next((x for x in r.responses if x.prompt_id == s.prompt_id), None)
                raw.append({
                    "model": r.model, "provider": r.provider,
                    "prompt_id": s.prompt_id, "score": s.score,
                    "passed": s.passed, "judge_reasoning": s.reasoning,
                    "latency_ms": resp.latency_ms if resp else 0,
                    "cost": resp.cost if resp else 0,
                    "error": resp.error if resp else None,
                })
        path = self.output_dir / "benchmark_raw.json"
        with open(path, "w") as f:
            json.dump(raw, f, indent=2)
        return path
