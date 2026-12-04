from __future__ import annotations

import asyncio
import json
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from pathlib import Path
from typing import Any

from app.confidence.loop import (
    ConfidenceRun,
    evaluate_route_confidence,
    run_with_confidence,
)
from app.confidence.provider import AnswerProvider
from app.logging import log_run, run_and_log
from app.logging.store import RequestRecord, RequestStore, get_store
from app.planner.planner import RouteDecision, route_only
from app.planner.routes import ROUTE_LARGE, ROUTE_MEDIUM, ROUTE_SMALL, build_graph

EmitFn = Callable[[dict[str, Any]], Awaitable[None] | None]

BENCHMARK_RESULTS_PATH = (
    Path(__file__).resolve().parents[2] / "bench" / "results" / "benchmark_results.json"
)

_LOG_LOCK = asyncio.Lock()


def _now_ms(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000.0


def _route_payload(
    *,
    run: ConfidenceRun | None,
    record: RequestRecord,
    decision: RouteDecision | None = None,
) -> dict[str, Any]:
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    if decision is not None:
        nodes = list(decision.nodes or [])
        edges = list(decision.edges or [])
    elif run is not None and run.signals is not None:
        graph = build_graph(run.final_route, risk=int(run.signals.risk))
        nodes = [n.to_dict() for n in graph.nodes]
        edges = [e.to_dict() for e in graph.edges]

    top_features = list(record.top_features or [])
    if (
        not top_features
        and decision is not None
        and decision.signals is not None
        and decision.signals.top_features
    ):
        top_features = list(decision.signals.top_features)

    difficulty = record.difficulty
    risk = record.risk
    if decision is not None and decision.signals is not None:
        if difficulty is None:
            difficulty = float(decision.signals.difficulty)
        if risk is None:
            risk = int(decision.signals.risk)

    return {
        "answer": record.answer if run is None else run.answer,
        "route": record.route_chosen if run is None else run.final_route,
        "cost": float(record.cost_usd if run is None else run.total_cost_usd),
        "latency": float(record.latency_ms if run is None else run.total_latency_ms),
        "reason": record.reason,
        "confidence": record.confidence if run is None else run.confidence,
        "rule": record.rule if run is None else run.rule,
        "escalations": record.escalations if run is None else run.escalations,
        "request_id": record.id,
        "nodes": nodes,
        "edges": edges,
        "error": record.error,
        "overhead_ms": float(record.overhead_ms),
        "top_features": top_features,
        "difficulty": difficulty,
        "risk": risk,
    }


async def handle_route(
    text: str,
    budget: float,
    *,
    store: RequestStore | None = None,
    provider: AnswerProvider | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    active = store or get_store()
    t0 = time.perf_counter()
    decision = route_only(text, budget)
    overhead_ms = _now_ms(t0)
    async with _LOG_LOCK:
        run, record = await run_and_log(
            text,
            store=active,
            budget=budget,
            provider=provider,
            decision=decision,
            overhead_ms=overhead_ms,
            **kwargs,
        )
    return _route_payload(run=run, record=record, decision=decision)


async def _emit(emit: EmitFn | None, payload: dict[str, Any]) -> None:
    if emit is None:
        return
    result = emit(payload)
    if asyncio.iscoroutine(result) or isinstance(result, Awaitable):
        await result  # type: ignore[misc]


async def _emit_node(
    emit: EmitFn | None,
    *,
    node_id: str,
    event: str,
    t0: float,
    latency_ms: float = 0.0,
    cost_usd: float = 0.0,
    error: str | None = None,
    detail: str | None = None,
) -> None:
    await _emit(
        emit,
        {
            "type": "node",
            "node_id": node_id,
            "event": event,
            "ts_ms": _now_ms(t0),
            "latency_ms": latency_ms,
            "cost_usd": cost_usd,
            "error": error,
            "detail": detail,
        },
    )


def _primary_node_for_route(route: int) -> str:
    if route <= ROUTE_SMALL:
        return "small_model"
    if route == ROUTE_MEDIUM:
        return "medium_model"
    return "large_model"


async def stream_route(
    text: str,
    budget: float,
    *,
    store: RequestStore | None = None,
    provider: AnswerProvider | None = None,
    emit: EmitFn | None = None,
    threshold: float | None = None,
    **kwargs: Any,
) -> dict[str, Any]:
    """Run a routed request while emitting live graph node events."""
    from app.confidence.combine import get_confidence_config
    from app.confidence.provider import LiveAnswerProvider
    from app.planner.routes import bump_route

    active = store or get_store()
    t0 = time.perf_counter()
    await _emit_node(emit, node_id="planner", event="started", t0=t0)

    decision = route_only(text, budget)
    overhead_ms = _now_ms(t0)
    await _emit_node(
        emit,
        node_id="planner",
        event="finished",
        t0=t0,
        latency_ms=overhead_ms,
        detail=decision.rule,
    )
    await _emit(
        emit,
        {
            "type": "graph",
            "route": decision.route,
            "rule": decision.rule,
            "reason": decision.reason,
            "nodes": list(decision.nodes or []),
            "edges": list(decision.edges or []),
        },
    )

    cfg = get_confidence_config()
    active_provider = provider or LiveAnswerProvider(
        verifier_retries=cfg.verifier_retries
    )
    thr = float(cfg.threshold if threshold is None else threshold)
    max_esc = int(cfg.max_escalations)
    route = int(decision.route)
    initial = route
    escalations = 0
    small_answers: list[str] | None = None
    steps = []
    risk = int(decision.signals.risk) if decision.signals is not None else 0

    while True:
        graph = build_graph(route, risk=risk)
        if route != initial or escalations:
            await _emit(
                emit,
                {
                    "type": "graph",
                    "route": route,
                    "rule": decision.rule,
                    "reason": decision.reason,
                    "nodes": [n.to_dict() for n in graph.nodes],
                    "edges": [e.to_dict() for e in graph.edges],
                    "escalation": escalations > 0,
                },
            )

        if route == ROUTE_MEDIUM:
            await _emit_node(emit, node_id="retrieve", event="started", t0=t0)
            await _emit_node(
                emit,
                node_id="retrieve",
                event="finished",
                t0=t0,
                detail="context ready",
            )

        primary = _primary_node_for_route(route)
        await _emit_node(emit, node_id=primary, event="started", t0=t0)
        if route == ROUTE_LARGE and risk:
            await _emit_node(emit, node_id="secondary_model", event="started", t0=t0)

        step = await evaluate_route_confidence(
            text,
            route,
            active_provider,
            config=cfg,
            threshold=thr,
            small_answers=small_answers,
            **{k: v for k, v in kwargs.items() if k == "query_id"},
        )
        steps.append(step)

        await _emit_node(
            emit,
            node_id=primary,
            event="finished",
            t0=t0,
            latency_ms=step.latency_ms,
            cost_usd=step.cost_usd,
            detail=f"confidence={step.confidence:.3f}",
        )
        if route == ROUTE_LARGE and risk:
            await _emit_node(
                emit,
                node_id="secondary_model",
                event="finished",
                t0=t0,
                latency_ms=step.latency_ms * 0.5,
                cost_usd=0.0,
            )
            await _emit_node(emit, node_id="compare", event="started", t0=t0)
            await _emit_node(
                emit,
                node_id="compare",
                event="finished",
                t0=t0,
                detail=step.verifier_reason or "compared",
            )
        elif route == ROUTE_LARGE:
            await _emit_node(emit, node_id="verifier", event="started", t0=t0)
            await _emit_node(
                emit,
                node_id="verifier",
                event="finished",
                t0=t0,
                detail=step.verifier_reason or f"score={step.verifier:.3f}",
            )

        if route <= ROUTE_SMALL:
            small_answers = list(step.samples)

        should_escalate = step.confidence < thr
        at_cap = route >= ROUTE_LARGE or escalations >= max_esc
        if (not should_escalate) or at_cap:
            step.escalated = False
            break

        step.escalated = True
        next_route = bump_route(route, 1)
        await _emit(
            emit,
            {
                "type": "escalate",
                "from_route": route,
                "to_route": next_route,
                "confidence": step.confidence,
                "threshold": thr,
            },
        )
        route = next_route
        escalations += 1
        if route == initial and escalations > 0:
            break

    final = steps[-1]
    run = ConfidenceRun(
        prompt=text,
        answer=final.answer,
        initial_route=initial,
        final_route=final.route,
        escalations=escalations,
        confidence=final.confidence,
        agreement=final.agreement,
        verifier=final.verifier,
        threshold=thr,
        steps=steps,
        signals=decision.signals,
        rule=decision.rule,
        reason=decision.reason,
        total_cost_usd=sum(s.cost_usd for s in steps),
        total_latency_ms=sum(s.latency_ms for s in steps),
        query_id=kwargs.get("query_id"),
    )
    async with _LOG_LOCK:
        record = log_run(run, store=active, overhead_ms=overhead_ms)
    payload = _route_payload(run=run, record=record, decision=decision)
    await _emit(emit, {"type": "done", **payload})
    return payload


async def iter_route_events(
    text: str,
    budget: float,
    *,
    store: RequestStore | None = None,
    provider: AnswerProvider | None = None,
    **kwargs: Any,
) -> AsyncIterator[dict[str, Any]]:
    queue: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

    async def emit(payload: dict[str, Any]) -> None:
        await queue.put(payload)

    async def runner() -> None:
        try:
            await stream_route(
                text,
                budget,
                store=store,
                provider=provider,
                emit=emit,
                **kwargs,
            )
        except Exception as exc:  # noqa: BLE001 — surface to client as event
            await queue.put({"type": "error", "detail": str(exc)})
        finally:
            await queue.put(None)

    task = asyncio.create_task(runner())
    try:
        while True:
            item = await queue.get()
            if item is None:
                break
            yield item
    finally:
        await task


def load_benchmark_results(path: Path | None = None) -> dict[str, Any]:
    target = path or BENCHMARK_RESULTS_PATH
    if not target.exists():
        raise FileNotFoundError(f"benchmark results not found: {target}")
    return json.loads(target.read_text(encoding="utf-8"))


async def run_demo_benchmark(
    *,
    n: int = 5,
    budget: float = 1.0,
    threshold: float = 0.55,
    emit: EmitFn | None = None,
) -> dict[str, Any]:
    """Small offline sample run for the live demo (recorded bank, no live APIs)."""
    from collections import Counter

    from app.confidence.bank import RecordedBank, ReplayAnswerProvider
    from app.confidence.combine import get_confidence_config
    from bench.dataset import load_split
    from bench.phase11 import _SignalCache
    from bench.record import recorded_path
    from bench.replay import run_to_trial
    from bench.runner import summarize

    rows = load_split("final")[:n]
    bank = RecordedBank.load(recorded_path("tiers.jsonl"), recorded_path("extras.jsonl"))
    provider = ReplayAnswerProvider(bank)
    cfg = get_confidence_config()
    cache = _SignalCache()
    rows_by_id = {r.id: r for r in rows}
    trials = []
    runs = []
    route_counter: Counter[str] = Counter()

    await _emit(emit, {"type": "progress", "done": 0, "total": len(rows), "status": "start"})
    for i, row in enumerate(rows, start=1):
        decision = cache.decide(row, float(budget))
        run = await run_with_confidence(
            row.text,
            budget=float(budget),
            provider=provider,
            config=cfg,
            threshold=threshold,
            query_id=row.id,
            decision=decision,
        )
        runs.append(run)
        trials.append(run_to_trial(run, row, bank))
        route_counter[str(run.final_route)] += 1
        await _emit(
            emit,
            {
                "type": "progress",
                "done": i,
                "total": len(rows),
                "query_id": row.id,
                "route": run.final_route,
                "passed": trials[-1].ok_pass,
                "status": "row",
            },
        )

    summary = summarize("demo_neuroroute", trials, rows_by_id)
    result = {
        "n": summary.n,
        "accuracy": summary.accuracy,
        "mean_cost": summary.mean_cost,
        "total_cost": summary.total_cost,
        "p95_latency_ms": summary.p95_latency_ms,
        "route_share": {
            k: v / max(len(rows), 1) for k, v in sorted(route_counter.items())
        },
        "budget": budget,
        "threshold": threshold,
        "query_ids": [r.id for r in rows],
    }
    await _emit(emit, {"type": "done", **result})
    return result
