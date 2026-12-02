from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Callable

from app.confidence.agreement import agreement_score, majority_answer
from app.confidence.combine import (
    ConfidenceConfig,
    ConfidenceScore,
    combine_confidence,
    get_confidence_config,
)
from app.confidence.provider import AnswerProvider, LiveAnswerProvider, SampledAnswer
from app.estimator.signals import Signals
from app.planner.planner import RouteDecision, plan, route_only
from app.planner.routes import ROUTE_LARGE, ROUTE_SMALL, bump_route


@dataclass
class ConfidenceStep:
    route: int
    answer: str
    agreement: float
    verifier: float
    confidence: float
    cost_usd: float
    latency_ms: float
    verifier_reason: str = ""
    samples: list[str] = field(default_factory=list)
    escalated: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ConfidenceRun:
    prompt: str
    answer: str
    initial_route: int
    final_route: int
    escalations: int
    confidence: float
    agreement: float
    verifier: float
    threshold: float
    steps: list[ConfidenceStep] = field(default_factory=list)
    signals: Signals | None = None
    rule: str | None = None
    reason: str | None = None
    total_cost_usd: float = 0.0
    total_latency_ms: float = 0.0
    query_id: str | None = None

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.signals is not None:
            data["signals"] = self.signals.to_dict()
        return data


async def _samples_for_route(
    provider: AnswerProvider,
    prompt: str,
    route: int,
    *,
    query_id: str | None,
    n_small: int = 3,
) -> list[SampledAnswer]:
    if route <= ROUTE_SMALL:
        out: list[SampledAnswer] = []
        for i in range(n_small):
            out.append(
                await provider.sample(
                    prompt, route=route, sample_index=i, query_id=query_id
                )
            )
        return out
    one = await provider.sample(
        prompt, route=route, sample_index=0, query_id=query_id
    )
    return [one]


async def evaluate_route_confidence(
    prompt: str,
    route: int,
    provider: AnswerProvider,
    *,
    query_id: str | None = None,
    config: ConfidenceConfig | None = None,
    threshold: float | None = None,
    small_answers: list[str] | None = None,
) -> ConfidenceStep:
    cfg = config or get_confidence_config()
    samples = await _samples_for_route(
        provider, prompt, route, query_id=query_id
    )
    texts = [s.text for s in samples if s.text.strip()]
    if route <= ROUTE_SMALL:
        agreement = agreement_score(
            texts, similarity_threshold=cfg.similarity_threshold
        )
        answer = majority_answer(
            texts, similarity_threshold=cfg.similarity_threshold
        )
        used_samples = texts
    else:
        answer = texts[0] if texts else ""
        if small_answers:
            agreement = agreement_score(
                small_answers, similarity_threshold=cfg.similarity_threshold
            )
            used_samples = list(small_answers)
        else:
            agreement = 1.0
            used_samples = texts

    v_score, v_reason, _ok = await provider.verify_score(
        prompt, answer, query_id=query_id, route=route
    )
    scored = combine_confidence(
        agreement, v_score, config=cfg, threshold=threshold
    )
    cost = sum(s.cost_usd for s in samples)
    latency = sum(s.latency_ms for s in samples)
    return ConfidenceStep(
        route=int(route),
        answer=answer,
        agreement=scored.agreement,
        verifier=scored.verifier,
        confidence=scored.confidence,
        cost_usd=cost,
        latency_ms=latency,
        verifier_reason=v_reason,
        samples=used_samples,
        escalated=scored.escalate,
    )


async def run_with_confidence(
    prompt: str,
    *,
    budget: float = 1.0,
    provider: AnswerProvider | None = None,
    config: ConfidenceConfig | None = None,
    threshold: float | None = None,
    max_escalations: int | None = None,
    query_id: str | None = None,
    decision: RouteDecision | None = None,
    plan_from_signals: Signals | None = None,
    route_only_fn: Callable[..., RouteDecision] | None = None,
) -> ConfidenceRun:
    cfg = config or get_confidence_config()
    active_provider = provider or LiveAnswerProvider(
        verifier_retries=cfg.verifier_retries
    )
    thr = float(cfg.threshold if threshold is None else threshold)
    max_esc = int(cfg.max_escalations if max_escalations is None else max_escalations)

    if decision is None:
        if plan_from_signals is not None:
            decision = plan(plan_from_signals, compute_budget=budget)
        else:
            fn = route_only_fn or route_only
            decision = fn(prompt, budget)

    route = int(decision.route)
    initial = route
    steps: list[ConfidenceStep] = []
    escalations = 0
    small_answers: list[str] | None = None
    final_step: ConfidenceStep | None = None

    while True:
        step = await evaluate_route_confidence(
            prompt,
            route,
            active_provider,
            query_id=query_id,
            config=cfg,
            threshold=thr,
            small_answers=small_answers,
        )
        if route <= ROUTE_SMALL:
            small_answers = list(step.samples)
        steps.append(step)
        final_step = step

        should_escalate = step.confidence < thr
        at_cap = route >= ROUTE_LARGE or escalations >= max_esc
        if (not should_escalate) or at_cap:
            step.escalated = False
            break

        step.escalated = True
        route = bump_route(route, 1)
        escalations += 1
        if route == initial and escalations > 0:
            break

    assert final_step is not None
    return ConfidenceRun(
        prompt=prompt,
        answer=final_step.answer,
        initial_route=initial,
        final_route=final_step.route,
        escalations=escalations,
        confidence=final_step.confidence,
        agreement=final_step.agreement,
        verifier=final_step.verifier,
        threshold=thr,
        steps=steps,
        signals=decision.signals,
        rule=decision.rule,
        reason=decision.reason,
        total_cost_usd=sum(s.cost_usd for s in steps),
        total_latency_ms=sum(s.latency_ms for s in steps),
        query_id=query_id,
    )
