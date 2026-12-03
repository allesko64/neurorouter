from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Protocol

from app.planner.routes import ROUTE_LARGE, ROUTE_MEDIUM, ROUTE_SMALL


@dataclass
class SampledAnswer:
    text: str
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    tokens_in: int = 0
    tokens_out: int = 0
    model_name: str = ""
    tier: str = ""
    error: str | None = None
    score: float | None = None
    meta: dict[str, Any] | None = None


class AnswerProvider(Protocol):
    async def sample(
        self,
        prompt: str,
        *,
        route: int,
        sample_index: int = 0,
        query_id: str | None = None,
    ) -> SampledAnswer: ...

    async def verify_score(
        self,
        prompt: str,
        answer: str,
        *,
        query_id: str | None = None,
        route: int | None = None,
    ) -> tuple[float, str, bool]: ...


def tier_for_route(route: int) -> str:
    if int(route) <= ROUTE_SMALL:
        return "small"
    if int(route) == ROUTE_MEDIUM:
        return "medium"
    return "large"


class LiveAnswerProvider:
    def __init__(
        self,
        *,
        call_model: Any | None = None,
        verifier_retries: int = 2,
    ) -> None:
        self._call_model = call_model
        self.verifier_retries = verifier_retries

    def _fn(self) -> Any:
        if self._call_model is not None:
            return self._call_model
        from app.models.wrapper import call_model

        return call_model

    async def sample(
        self,
        prompt: str,
        *,
        route: int,
        sample_index: int = 0,
        query_id: str | None = None,
    ) -> SampledAnswer:
        tier = tier_for_route(route)
        if route == ROUTE_MEDIUM:
            from app.rag.retrieve import retrieve

            try:
                hit = await retrieve(prompt, top_k=3)
                block = "\n".join(f"- {p.text}" for p in hit.passages)
                content = f"Context:\n{block}\n\nQuestion: {prompt}" if block else prompt
            except Exception:
                content = prompt
        else:
            content = prompt
        from app.safety.prompts import with_guardrails

        result = await self._fn()(
            tier,
            with_guardrails(content),
            temperature=0.0 if sample_index == 0 else 0.7,
            use_cache=sample_index == 0,
        )
        return SampledAnswer(
            text=str(getattr(result, "text", "") or ""),
            cost_usd=float(getattr(result, "cost_usd", 0.0) or 0.0),
            latency_ms=float(getattr(result, "latency_ms", 0.0) or 0.0),
            tokens_in=int(getattr(result, "tokens_in", 0) or 0),
            tokens_out=int(getattr(result, "tokens_out", 0) or 0),
            model_name=str(getattr(result, "model_name", "") or ""),
            tier=tier,
            error=getattr(result, "error", None),
        )

    async def verify_score(
        self,
        prompt: str,
        answer: str,
        *,
        query_id: str | None = None,
        route: int | None = None,
    ) -> tuple[float, str, bool]:
        from app.confidence.verifier import verify_answer

        parsed = await verify_answer(
            prompt,
            answer,
            call_model=self._fn(),
            retries=self.verifier_retries,
        )
        return parsed.score, parsed.reason, parsed.parsed
