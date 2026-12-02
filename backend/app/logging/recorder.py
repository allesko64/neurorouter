from __future__ import annotations

import time
from typing import Any

from app.confidence.loop import ConfidenceRun, run_with_confidence
from app.confidence.provider import AnswerProvider
from app.estimator.signals import Signals
from app.logging.store import RequestRecord, RequestStore, get_store, make_record
from app.planner.planner import RouteDecision, route_only


def why_route_reason(
    *,
    rule: str | None,
    reason: str | None,
    signals: Signals | None,
    escalations: int = 0,
    error: str | None = None,
) -> str:
    if error:
        base = f"error: {error}"
    elif reason and reason.strip():
        base = reason.strip()
    elif rule:
        base = f"matched rule '{rule}'"
    else:
        base = "route decision unavailable"

    bits = [base]
    if signals is not None:
        top = signals.top_features[:3] if signals.top_features else []
        if top:
            names = []
            for feat in top:
                if isinstance(feat, dict):
                    names.append(str(feat.get("name") or feat))
                else:
                    names.append(str(feat))
            bits.append(f"top features: {', '.join(names)}")
        bits.append(
            f"difficulty={float(signals.difficulty):.3f}, risk={int(signals.risk)}"
        )
    if escalations:
        bits.append(f"escalations={escalations}")
    return "; ".join(bits)


def record_from_run(
    run: ConfidenceRun,
    *,
    overhead_ms: float = 0.0,
    correct: int | None = None,
    tokens_in: int = 0,
    tokens_out: int = 0,
    error: str | None = None,
) -> RequestRecord:
    signals = run.signals
    features: dict[str, Any] = {}
    top_features: list[dict[str, Any]] = []
    difficulty = None
    risk = None
    if signals is not None:
        features = {
            "domain": signals.domain,
            "length": signals.length,
            "sensitive_data": signals.sensitive_data,
            "question_type": signals.question_type,
        }
        top_features = list(signals.top_features or [])
        difficulty = float(signals.difficulty)
        risk = int(signals.risk)

    routes_visited = [s.route for s in run.steps] or [run.final_route]
    reason = why_route_reason(
        rule=run.rule,
        reason=run.reason,
        signals=signals,
        escalations=run.escalations,
        error=error,
    )
    return make_record(
        text=run.prompt,
        reason=reason,
        features=features,
        difficulty=difficulty,
        risk=risk,
        route_chosen=run.final_route,
        routes_visited=routes_visited,
        escalations=run.escalations,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=run.total_cost_usd,
        latency_ms=run.total_latency_ms,
        overhead_ms=overhead_ms,
        confidence=run.confidence,
        correct=correct,
        rule=run.rule,
        top_features=top_features,
        error=error,
        query_id=run.query_id,
        answer=run.answer,
    )


def log_failure(
    text: str,
    error: str,
    *,
    store: RequestStore | None = None,
    overhead_ms: float = 0.0,
    decision: RouteDecision | None = None,
    query_id: str | None = None,
) -> RequestRecord:
    active = store or get_store()
    signals = decision.signals if decision is not None else None
    reason = why_route_reason(
        rule=decision.rule if decision else "fail_safe",
        reason=decision.reason if decision else None,
        signals=signals,
        error=error,
    )
    record = make_record(
        text=text,
        reason=reason,
        features={
            "domain": signals.domain if signals else None,
            "length": signals.length if signals else len(text),
        },
        difficulty=float(signals.difficulty) if signals else None,
        risk=int(signals.risk) if signals else None,
        route_chosen=decision.route if decision else None,
        routes_visited=[decision.route] if decision else [],
        escalations=0,
        overhead_ms=overhead_ms,
        rule=decision.rule if decision else "fail_safe",
        top_features=list(signals.top_features) if signals else [],
        error=error,
        query_id=query_id,
    )
    return active.insert(record)


def log_run(
    run: ConfidenceRun,
    *,
    store: RequestStore | None = None,
    overhead_ms: float = 0.0,
    correct: int | None = None,
    tokens_in: int = 0,
    tokens_out: int = 0,
    error: str | None = None,
) -> RequestRecord:
    active = store or get_store()
    record = record_from_run(
        run,
        overhead_ms=overhead_ms,
        correct=correct,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        error=error,
    )
    return active.insert(record)


async def run_and_log(
    prompt: str,
    *,
    store: RequestStore | None = None,
    budget: float = 1.0,
    provider: AnswerProvider | None = None,
    query_id: str | None = None,
    correct: int | None = None,
    decision: RouteDecision | None = None,
    estimate_fn: Any | None = None,
    overhead_ms: float | None = None,
    **kwargs: Any,
) -> tuple[ConfidenceRun | None, RequestRecord]:
    active = store or get_store()
    active_decision = decision
    measured_overhead = 0.0
    try:
        if active_decision is None:
            t0 = time.perf_counter()
            active_decision = route_only(
                prompt, budget, estimate_fn=estimate_fn
            )
            measured_overhead = (time.perf_counter() - t0) * 1000
        overhead = (
            float(overhead_ms) if overhead_ms is not None else measured_overhead
        )

        run = await run_with_confidence(
            prompt,
            budget=budget,
            provider=provider,
            query_id=query_id,
            decision=active_decision,
            **kwargs,
        )
        record = log_run(
            run,
            store=active,
            overhead_ms=overhead,
            correct=correct,
        )
        return run, record
    except Exception as exc:
        overhead = (
            float(overhead_ms) if overhead_ms is not None else measured_overhead
        )
        record = log_failure(
            prompt,
            str(exc),
            store=active,
            overhead_ms=overhead,
            decision=active_decision,
            query_id=query_id,
        )
        return None, record
