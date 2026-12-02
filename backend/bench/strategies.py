from __future__ import annotations

from typing import Any

from app.models.wrapper import call_model
from bench.runner import TrialResult
from bench.schema import QueryRow
from bench.scoring import score_answer


BRIEF_SYSTEM = (
    "Answer briefly and directly. Do not narrate your reasoning. "
    "If a final numeric or letter answer is required, put it clearly at the end."
)


def _messages(row: QueryRow) -> list[dict[str, str]]:
    return [
        {"role": "system", "content": BRIEF_SYSTEM},
        {"role": "user", "content": row.text},
    ]


async def call_tier(
    tier: str,
    row: QueryRow,
    **opts: Any,
) -> TrialResult:
    result = await call_model(tier, _messages(row), **opts)
    answer = result.text or ""
    score = 0.0 if result.error else score_answer(row, answer)
    return TrialResult(
        query_id=row.id,
        group=row.group,
        tier=tier,
        answer=answer,
        score=score,
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
        cost_usd=result.cost_usd,
        latency_ms=result.latency_ms,
        model_name=result.model_name,
        error=result.error,
    )


async def always_small(row: QueryRow, **opts: Any) -> TrialResult:
    return await call_tier("small", row, **opts)


async def always_large(row: QueryRow, **opts: Any) -> TrialResult:
    return await call_tier("large", row, **opts)


async def always_medium(row: QueryRow, **opts: Any) -> TrialResult:
    return await call_tier("medium", row, **opts)
