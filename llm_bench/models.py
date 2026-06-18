"""Data models for the benchmark tool."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Prompt:
    """A single test prompt with metadata."""
    id: str
    content: str
    category: str = "general"
    difficulty: str = "medium"
    expected_hint: str = ""
    reference_answer: str = ""


@dataclass
class ModelResponse:
    """Response from a single model for a single prompt."""
    prompt_id: str
    model: str
    provider: str = ""
    content: str = ""
    latency_ms: float = 0.0
    input_tokens: int = 0
    output_tokens: int = 0
    cost: float = 0.0
    error: Optional[str] = None


@dataclass
class Score:
    """Evaluation score for a single response."""
    prompt_id: str
    model: str
    score: float = 0.0
    reasoning: str = ""
    passed: bool = False


@dataclass
class BenchmarkResult:
    """Aggregated results for one model across all prompts."""
    model: str
    provider: str = ""
    avg_score: float = 0.0
    avg_latency_ms: float = 0.0
    total_cost: float = 0.0
    pass_rate: float = 0.0
    scores: list[Score] = field(default_factory=list)
    responses: list[ModelResponse] = field(default_factory=list)
    errors: int = 0

    @property
    def cost_per_pass(self) -> float:
        passed = sum(1 for s in self.scores if s.passed)
        return self.total_cost / passed if passed > 0 else float("inf")
