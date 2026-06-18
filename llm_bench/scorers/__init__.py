"""Scoring strategies for evaluating LLM responses."""

from abc import ABC, abstractmethod
import json

from llm_bench.models import Prompt, ModelResponse, Score


class BaseScorer(ABC):
    """Abstract scorer."""

    @abstractmethod
    def score(self, prompt: Prompt, response: ModelResponse) -> Score:
        ...


class LLMJudgeScorer(BaseScorer):
    """LLM-as-Judge: uses a model to evaluate response quality (0-10 scale).

    Criteria: correctness (4pt), relevance (3pt), completeness (3pt).
    """

    JUDGE_PROMPT = """You are an expert evaluator of LLM responses. Score the following response on a scale of 0-10.

Prompt: {prompt_content}
Expected hint (optional): {hint}

Response to evaluate:
{response_content}

Criteria:
- Correctness: accurate and factual (0-4 points)
- Relevance: stays on topic and addresses the question (0-3 points)
- Completeness: thorough and covers all aspects (0-3 points)

Respond in exactly this JSON format (no markdown, no code fences):
{{"score": <0-10>, "reasoning": "<brief justification in 1-2 sentences>", "passed": <true if score >= 6>}}
"""

    def __init__(self, judge_model: str = "gpt-4o-mini", temperature: float = 0.0):
        self.judge_model = judge_model
        self.temperature = temperature

    def score(self, prompt: Prompt, response: ModelResponse) -> Score:
        if response.error:
            return Score(
                prompt_id=prompt.id, model=response.model,
                score=0.0, reasoning=f"Error: {response.error}", passed=False,
            )

        from litellm import completion

        judge_text = self.JUDGE_PROMPT.format(
            prompt_content=prompt.content,
            hint=prompt.expected_hint or "N/A",
            response_content=response.content,
        )
        try:
            resp = completion(
                model=self.judge_model,
                messages=[{"role": "user", "content": judge_text}],
                temperature=self.temperature, max_tokens=512,
            )
            raw = (resp.choices[0].message.content or "").strip()
            raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            data = json.loads(raw)
            score_val = max(0.0, min(10.0, float(data.get("score", 0)))) / 10.0
            return Score(
                prompt_id=prompt.id, model=response.model,
                score=score_val, reasoning=data.get("reasoning", ""),
                passed=data.get("passed", score_val >= 0.6),
            )
        except Exception as e:
            return Score(
                prompt_id=prompt.id, model=response.model,
                score=0.0, reasoning=f"Judge error: {e}", passed=False,
            )


class ReferenceScorer(BaseScorer):
    """Compares response to a reference answer using LLM judge."""

    PROMPT = """Compare the following answer to the reference answer. Score 0-10.

Question: {prompt_content}

Reference answer:
{reference_answer}

Answer to evaluate:
{response_content}

Is the answer semantically equivalent to the reference?
Respond in JSON: {{"score": <0-10>, "reasoning": "<...>", "passed": <true if score >= 7>}}
"""

    def __init__(self, judge_model: str = "gpt-4o-mini"):
        self.judge_model = judge_model

    def score(self, prompt: Prompt, response: ModelResponse) -> Score:
        if not prompt.reference_answer:
            return Score(prompt_id=prompt.id, model=response.model, score=0.5, passed=True, reasoning="No reference set")
        if response.error:
            return Score(prompt_id=prompt.id, model=response.model, score=0.0, passed=False, reasoning=response.error)

        from litellm import completion

        text = self.PROMPT.format(
            prompt_content=prompt.content,
            reference_answer=prompt.reference_answer,
            response_content=response.content,
        )
        try:
            resp = completion(model=self.judge_model, messages=[{"role": "user", "content": text}], temperature=0.0, max_tokens=512)
            raw = (resp.choices[0].message.content or "").strip()
            raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            data = json.loads(raw)
            s = max(0.0, min(10.0, float(data.get("score", 0)))) / 10.0
            return Score(prompt_id=prompt.id, model=response.model, score=s, reasoning=data.get("reasoning", ""), passed=data.get("passed", s >= 0.7))
        except Exception as e:
            return Score(prompt_id=prompt.id, model=response.model, score=0.0, reasoning=f"Error: {e}", passed=False)


class KeywordScorer(BaseScorer):
    """Simple keyword-based scorer (no LLM needed). Good for quick smoke tests."""

    def __init__(self, keywords: dict[str, list[str]] | None = None):
        self.keywords = keywords or {}

    def score(self, prompt: Prompt, response: ModelResponse) -> Score:
        if response.error:
            return Score(prompt_id=prompt.id, model=response.model, score=0.0, passed=False, reasoning=response.error)

        keywords = self.keywords.get(prompt.id, [])
        if not keywords:
            return Score(prompt_id=prompt.id, model=response.model, score=0.5, passed=True, reasoning="No keywords defined")

        content_lower = response.content.lower()
        found = sum(1 for kw in keywords if kw.lower() in content_lower)
        ratio = found / len(keywords)
        return Score(
            prompt_id=prompt.id, model=response.model,
            score=ratio, passed=ratio >= 0.5,
            reasoning=f"Found {found}/{len(keywords)} keywords",
        )
