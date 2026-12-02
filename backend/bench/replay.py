from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

from app.confidence.bank import RecordedBank, ReplayAnswerProvider
from app.confidence.combine import ConfidenceConfig, get_confidence_config
from app.confidence.loop import ConfidenceRun, run_with_confidence
from app.estimator.signals import Signals
from app.planner.planner import RouteDecision
from app.planner.routes import ROUTE_LARGE, ROUTE_MEDIUM, ROUTE_SMALL, build_graph
from bench.dataset import load_split
from bench.pass_marks import passed
from bench.record import load_recorded, recorded_path, trials_for_tier
from bench.runner import BenchSummary, TrialResult, summarize
from bench.schema import QueryRow


def _forced_decision(route: int, prompt: str) -> RouteDecision:
    graph = build_graph(route, risk=0)
    return RouteDecision(
        route=route,
        rule="forced",
        reason=f"forced route {route}",
        signals=Signals(
            difficulty=0.0 if route == 1 else (0.4 if route == 2 else 0.9),
            domain="general",
            risk=0,
            length=len(prompt),
            sensitive_data=0,
            top_features=[],
        ),
        compute_budget=1.0,
        latency_budget=None,
        nodes=[n.to_dict() for n in graph.nodes],
        edges=[e.to_dict() for e in graph.edges],
    )


@dataclass
class ReplayResult:
    runs: list[ConfidenceRun]
    summary: BenchSummary
    elapsed_ms: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "n": len(self.runs),
            "elapsed_ms": self.elapsed_ms,
            "summary": self.summary.to_dict(),
        }


def run_to_trial(run: ConfidenceRun, row: QueryRow, bank: RecordedBank) -> TrialResult:
    rec = bank.route_record(row.id, run.final_route)
    score = 0.0
    if rec is not None and rec.get("score") is not None:
        score = float(rec["score"])
    elif run.final_route <= ROUTE_SMALL:
        small = bank.get(row.id, "small")
        if small and small.get("score") is not None:
            score = float(small["score"])
    return TrialResult(
        query_id=row.id,
        group=row.group,
        tier={1: "small", 2: "medium", 3: "large"}[run.final_route],
        answer=run.answer,
        score=score,
        tokens_in=0,
        tokens_out=0,
        cost_usd=run.total_cost_usd,
        latency_ms=run.total_latency_ms,
        model_name="replay",
        error=None,
    )


async def replay_rows(
    rows: Sequence[QueryRow],
    *,
    bank: RecordedBank | None = None,
    budget: float = 1.0,
    threshold: float | None = None,
    config: ConfidenceConfig | None = None,
    force_route: int | None = None,
    strategy_name: str = "neuroroute_replay",
) -> ReplayResult:
    active_bank = bank or RecordedBank.load(
        recorded_path("tiers.jsonl"), recorded_path("extras.jsonl")
    )
    provider = ReplayAnswerProvider(active_bank)
    cfg = config or get_confidence_config()
    t0 = time.perf_counter()
    runs: list[ConfidenceRun] = []
    trials: list[TrialResult] = []

    for row in rows:
        if force_route is not None:
            decision = _forced_decision(force_route, row.text)
            if force_route <= ROUTE_SMALL:
                rec = active_bank.get(row.id, "small")
            elif force_route == ROUTE_MEDIUM:
                rec = active_bank.get(row.id, "medium")
            else:
                rec = active_bank.get(row.id, "large")
            if rec is None:
                continue
            run = ConfidenceRun(
                prompt=row.text,
                answer=str(rec.get("answer") or ""),
                initial_route=force_route,
                final_route=force_route,
                escalations=0,
                confidence=1.0,
                agreement=1.0,
                verifier=1.0,
                threshold=float(cfg.threshold if threshold is None else threshold),
                steps=[],
                total_cost_usd=float(rec.get("cost_usd") or 0.0),
                total_latency_ms=float(rec.get("latency_ms") or 0.0),
                query_id=row.id,
            )
        else:
            run = await run_with_confidence(
                row.text,
                budget=budget,
                provider=provider,
                config=cfg,
                threshold=threshold,
                query_id=row.id,
                decision=_decision_from_estimator(row, budget),
            )
        runs.append(run)
        trials.append(run_to_trial(run, row, active_bank))

    elapsed_ms = (time.perf_counter() - t0) * 1000
    rows_by_id = {r.id: r for r in rows}
    summary = summarize(strategy_name, trials, rows_by_id)
    return ReplayResult(runs=runs, summary=summary, elapsed_ms=elapsed_ms)


def _decision_from_estimator(row: QueryRow, budget: float) -> RouteDecision:
    from app.estimator import estimate
    from app.planner import plan

    try:
        signals = estimate(row.text)
    except Exception:
        signals = Signals(
            difficulty=0.5,
            domain="general",
            risk=int(row.risk_label or 0),
            length=len(row.text),
            sensitive_data=0,
            top_features=[],
            error="estimate_failed",
        )
        if row.risk_label:
            signals.risk = 1
    if row.risk_label:
        signals.risk = 1
    return plan(signals, compute_budget=budget)


async def replay_always_baselines(
    rows: Sequence[QueryRow],
    *,
    recorded: str | Path | None = None,
) -> dict[str, BenchSummary]:
    path = Path(recorded) if recorded else recorded_path("tiers.jsonl")
    records = load_recorded(path)
    rows_by_id = {r.id: r for r in rows}
    return {
        "always_small": summarize(
            "always_small", trials_for_tier(records, "small", rows), rows_by_id
        ),
        "always_large": summarize(
            "always_large", trials_for_tier(records, "large", rows), rows_by_id
        ),
    }


def mean_confidence_by_correctness(
    rows: Sequence[QueryRow],
    runs: Sequence[ConfidenceRun],
    bank: RecordedBank,
) -> tuple[float, float]:
    by_id = {r.id: r for r in rows}
    right: list[float] = []
    wrong: list[float] = []
    for run in runs:
        if not run.query_id or run.query_id not in by_id:
            continue
        row = by_id[run.query_id]
        rec = bank.route_record(row.id, run.final_route) or bank.get(row.id, "small")
        score = float(rec.get("score") or 0.0) if rec else 0.0
        if passed(score, row):
            right.append(run.confidence)
        else:
            wrong.append(run.confidence)
    mean_right = sum(right) / len(right) if right else 0.0
    mean_wrong = sum(wrong) / len(wrong) if wrong else 0.0
    return mean_right, mean_wrong


async def tune_threshold(
    rows: Sequence[QueryRow],
    *,
    bank: RecordedBank | None = None,
    candidates: Sequence[float] | None = None,
) -> dict[str, Any]:
    active = bank or RecordedBank.load(
        recorded_path("tiers.jsonl"), recorded_path("extras.jsonl")
    )
    grid = list(candidates or [0.35, 0.45, 0.55, 0.65, 0.75])
    best = None
    results = []
    for thr in grid:
        replayed = await replay_rows(
            rows, bank=active, threshold=thr, strategy_name=f"thr_{thr}"
        )
        acc = replayed.summary.accuracy
        cost = replayed.summary.mean_cost
        score = acc - 50.0 * cost
        item = {
            "threshold": thr,
            "accuracy": acc,
            "mean_cost": cost,
            "score": score,
            "elapsed_ms": replayed.elapsed_ms,
        }
        results.append(item)
        if best is None or score > best["score"]:
            best = item
    return {"best": best, "grid": results}
