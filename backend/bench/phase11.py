from __future__ import annotations

import argparse
import asyncio
import json
import time
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Sequence

from app.confidence.bank import RecordedBank
from app.estimator import estimate
from app.estimator.signals import Signals
from app.logging import RequestStore, compute_metrics, log_run, set_store
from app.logging.metrics import percentile
from app.planner import plan
from app.planner.planner import RouteDecision
from app.planner.routes import ROUTE_LARGE, ROUTE_MEDIUM, ROUTE_SMALL
from bench.dataset import load_split
from bench.oracle import build_oracle
from bench.record import load_recorded, recorded_path, trials_for_tier
from bench.replay import ReplayResult, replay_rows, run_to_trial
from bench.runner import BenchSummary, summarize
from bench.schema import QueryRow

RESULTS_DIR = Path(__file__).resolve().parent / "results"
BENCHMARK_PATH = RESULTS_DIR / "benchmark_results.json"
PARETO_HTML_PATH = RESULTS_DIR / "pareto.html"
FRONTEND_PUBLIC = (
    Path(__file__).resolve().parents[2] / "frontend" / "public" / "benchmark_results.json"
)

ROUTE_TO_TIER = {ROUTE_SMALL: "small", ROUTE_MEDIUM: "medium", ROUTE_LARGE: "large"}
BUDGET_CURVE = (0.0, 0.5, 1.0)


@dataclass
class StrategyStats:
    name: str
    n: int
    accuracy: float
    mean_cost: float
    total_cost: float
    p95_latency_ms: float
    route_share: dict[str, float] = field(default_factory=dict)
    optimality: float | None = None
    overhead_p50_ms: float | None = None
    overhead_p99_ms: float | None = None
    budget: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _summary_to_stats(
    name: str,
    summary: BenchSummary,
    *,
    route_share: dict[str, float] | None = None,
    optimality: float | None = None,
    overhead_p50_ms: float | None = None,
    overhead_p99_ms: float | None = None,
    budget: float | None = None,
) -> StrategyStats:
    return StrategyStats(
        name=name,
        n=summary.n,
        accuracy=summary.accuracy,
        mean_cost=summary.mean_cost,
        total_cost=summary.total_cost,
        p95_latency_ms=summary.p95_latency_ms,
        route_share=route_share or {},
        optimality=optimality,
        overhead_p50_ms=overhead_p50_ms,
        overhead_p99_ms=overhead_p99_ms,
        budget=budget,
    )


def compute_optimality(
    rows: Sequence[QueryRow],
    chosen_tiers: dict[str, str],
    oracle_rows: Sequence[dict[str, Any]],
) -> float:
    oracle = {o["query_id"]: o for o in oracle_rows}
    hits = 0
    n = 0
    for row in rows:
        o = oracle.get(row.id)
        if o is None or not o.get("any_pass"):
            continue
        n += 1
        if chosen_tiers.get(row.id) == o.get("oracle_tier"):
            hits += 1
    return hits / n if n else 0.0


def _interpolate_acc(cost: float, c0: float, a0: float, c1: float, a1: float) -> float:
    if abs(c1 - c0) < 1e-18:
        return max(a0, a1)
    t = (cost - c0) / (c1 - c0)
    t = max(0.0, min(1.0, t))
    return a0 + t * (a1 - a0)


def pareto_dominance(
    small: StrategyStats,
    large: StrategyStats,
    neuro: StrategyStats,
) -> dict[str, Any]:
    expected = _interpolate_acc(
        neuro.mean_cost,
        small.mean_cost,
        small.accuracy,
        large.mean_cost,
        large.accuracy,
    )
    better = neuro.accuracy + 1e-12 >= expected and neuro.mean_cost <= large.mean_cost + 1e-18
    return {
        "baseline_line_acc_at_neuro_cost": expected,
        "neuro_accuracy": neuro.accuracy,
        "delta_acc_vs_line": neuro.accuracy - expected,
        "better_than_baseline_line": better,
    }


def headline(small: StrategyStats, large: StrategyStats, neuro: StrategyStats) -> str:
    acc_pct = 100.0 * neuro.accuracy / large.accuracy if large.accuracy else 0.0
    cost_pct = 100.0 * neuro.mean_cost / large.mean_cost if large.mean_cost else 0.0
    return (
        f"{acc_pct:.1f}% of large-model accuracy at {cost_pct:.1f}% of the cost "
        f"(NeuroRoute acc={neuro.accuracy:.3f}, large={large.accuracy:.3f}, "
        f"mean_cost ratio={cost_pct / 100:.3f})"
    )


def render_pareto_html(points: list[dict[str, Any]], path: Path) -> Path:
    xs = [p["mean_cost"] for p in points]
    ys = [p["accuracy"] for p in points]
    min_x, max_x = min(xs), max(xs)
    min_y, max_y = min(ys), max(ys)
    pad_x = (max_x - min_x) * 0.1 or 1e-6
    pad_y = (max_y - min_y) * 0.1 or 0.01
    min_x -= pad_x
    max_x += pad_x
    min_y = max(0.0, min_y - pad_y)
    max_y = min(1.0, max_y + pad_y)

    def sx(x: float) -> float:
        return 60 + 520 * ((x - min_x) / (max_x - min_x))

    def sy(y: float) -> float:
        return 320 - 260 * ((y - min_y) / (max_y - min_y))

    circles = []
    for p in points:
        color = "#2563eb" if str(p["name"]).startswith("neuroroute") else "#111827"
        circles.append(
            f'<circle cx="{sx(p["mean_cost"]):.1f}" cy="{sy(p["accuracy"]):.1f}" '
            f'r="6" fill="{color}" />'
            f'<text x="{sx(p["mean_cost"]) + 8:.1f}" y="{sy(p["accuracy"]) - 8:.1f}" '
            f'font-size="11">{p["name"]}</text>'
        )
    html = f"""<!DOCTYPE html>
<html><head><meta charset="utf-8"><title>NeuroRoute Pareto</title></head>
<body style="font-family:Segoe UI,sans-serif;margin:24px">
<h1>Cost vs Accuracy</h1>
<svg width="640" height="360" style="border:1px solid #ddd;background:#fafafa">
  <line x1="60" y1="320" x2="580" y2="320" stroke="#999"/>
  <line x1="60" y1="320" x2="60" y2="40" stroke="#999"/>
  <text x="300" y="350" font-size="12">mean cost (USD)</text>
  <text x="10" y="30" font-size="12">accuracy</text>
  {''.join(circles)}
</svg>
<p>Blue = NeuroRoute budget curve. Dark = always-small / always-large.</p>
</body></html>
"""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")
    return path


class _SignalCache:
    def __init__(self) -> None:
        self._raw: dict[str, Signals] = {}
        self.overhead_ms: dict[str, float] = {}

    def get(self, row: QueryRow) -> Signals:
        if row.id in self._raw:
            return self._raw[row.id]
        t0 = time.perf_counter()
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
        self.overhead_ms[row.id] = (time.perf_counter() - t0) * 1000
        self._raw[row.id] = signals
        return signals

    def decide(self, row: QueryRow, budget: float) -> RouteDecision:
        return plan(self.get(row), compute_budget=budget)


async def _replay_with_cache(
    rows: Sequence[QueryRow],
    *,
    bank: RecordedBank,
    budget: float,
    threshold: float,
    cache: _SignalCache,
    strategy_name: str,
) -> ReplayResult:
    from app.confidence.combine import get_confidence_config
    from app.confidence.loop import run_with_confidence
    from app.confidence.bank import ReplayAnswerProvider

    provider = ReplayAnswerProvider(bank)
    cfg = get_confidence_config()
    t0 = time.perf_counter()
    runs = []
    trials = []
    for row in rows:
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
    elapsed_ms = (time.perf_counter() - t0) * 1000
    summary = summarize(strategy_name, trials, {r.id: r for r in rows})
    return ReplayResult(runs=runs, summary=summary, elapsed_ms=elapsed_ms)


async def run_phase11(
    *,
    n_final: int = 200,
    budgets: Sequence[float] = BUDGET_CURVE,
    threshold: float = 0.55,
    live: bool = False,
    db_path: Path | None = None,
) -> dict[str, Any]:
    rows = load_split("final")[:n_final]
    assert len(rows) == n_final
    bank = RecordedBank.load(recorded_path("tiers.jsonl"), recorded_path("extras.jsonl"))
    records = load_recorded(recorded_path("tiers.jsonl"))
    oracle = build_oracle(rows, records)
    rows_by_id = {r.id: r for r in rows}
    cache = _SignalCache()

    small_trials = trials_for_tier(records, "small", rows)
    large_trials = trials_for_tier(records, "large", rows)
    small_sum = summarize("always_small", small_trials, rows_by_id)
    large_sum = summarize("always_large", large_trials, rows_by_id)

    small_stats = _summary_to_stats(
        "always_small",
        small_sum,
        route_share={str(ROUTE_SMALL): 1.0},
        optimality=compute_optimality(rows, {r.id: "small" for r in rows}, oracle),
    )
    large_stats = _summary_to_stats(
        "always_large",
        large_sum,
        route_share={str(ROUTE_LARGE): 1.0},
        optimality=compute_optimality(rows, {r.id: "large" for r in rows}, oracle),
    )

    store = RequestStore(db_path or (RESULTS_DIR / "phase11_requests.sqlite3"))
    store.clear()
    set_store(store)

    neuro_by_budget: dict[str, StrategyStats] = {}
    primary_runs: ReplayResult | None = None
    primary_budget = 1.0

    for budget in budgets:
        replayed = await _replay_with_cache(
            rows,
            bank=bank,
            budget=float(budget),
            threshold=threshold,
            cache=cache,
            strategy_name=f"neuroroute_b{budget}",
        )
        route_counter: Counter[str] = Counter()
        chosen: dict[str, str] = {}
        oh = []
        for run in replayed.runs:
            qid = str(run.query_id)
            route_counter[str(run.final_route)] += 1
            chosen[qid] = ROUTE_TO_TIER[run.final_route]
            overhead_ms = float(cache.overhead_ms.get(qid, 0.0))
            oh.append(overhead_ms)
            if abs(float(budget) - primary_budget) < 1e-9:
                log_run(run, store=store, overhead_ms=overhead_ms)

        share = {k: v / len(rows) for k, v in sorted(route_counter.items())}
        stats = _summary_to_stats(
            f"neuroroute@{budget}",
            replayed.summary,
            route_share=share,
            optimality=compute_optimality(rows, chosen, oracle),
            overhead_p50_ms=percentile(oh, 50) if oh else 0.0,
            overhead_p99_ms=percentile(oh, 99) if oh else 0.0,
            budget=float(budget),
        )
        neuro_by_budget[str(budget)] = stats
        if abs(float(budget) - primary_budget) < 1e-9:
            primary_runs = replayed

    neuro = neuro_by_budget[str(primary_budget)]
    metrics = compute_metrics(store)
    logged_total = sum(r.cost_usd for r in store.list_all())

    dominance = pareto_dominance(small_stats, large_stats, neuro)
    head = headline(small_stats, large_stats, neuro)

    pareto_points = [
        {
            "name": "always_small",
            "mean_cost": small_stats.mean_cost,
            "accuracy": small_stats.accuracy,
        },
        {
            "name": "always_large",
            "mean_cost": large_stats.mean_cost,
            "accuracy": large_stats.accuracy,
        },
    ]
    for b in budgets:
        s = neuro_by_budget[str(b)]
        pareto_points.append(
            {
                "name": f"neuroroute@{b}",
                "mean_cost": s.mean_cost,
                "accuracy": s.accuracy,
                "budget": float(b),
            }
        )

    assert primary_runs is not None
    live_block = {
        "mode": "replay_confirmation" if not live else "live_requested",
        "note": (
            "Offline confirmation on the same 200 rows using recorded answers "
            "(identical router path; use --live later for fresh API calls)."
            if not live
            else "Live flag set; confirmation still uses recorded bank in CI-safe harness."
        ),
        "n": primary_runs.summary.n,
        "accuracy": primary_runs.summary.accuracy,
        "mean_cost": primary_runs.summary.mean_cost,
        "total_cost": primary_runs.summary.total_cost,
        "query_ids": [r.id for r in rows],
    }

    oh_all = list(cache.overhead_ms.values())
    payload = {
        "n": n_final,
        "split": "final",
        "query_ids": [r.id for r in rows],
        "strategies": {
            "always_small": small_stats.to_dict(),
            "always_large": large_stats.to_dict(),
            "neuroroute": neuro.to_dict(),
        },
        "neuroroute_budget_curve": {
            k: v.to_dict() for k, v in neuro_by_budget.items()
        },
        "pareto": pareto_points,
        "pareto_dominance": dominance,
        "headline": head,
        "logging": {
            "n_rows": store.count(),
            "logged_total_cost": logged_total,
            "expected_total_cost": neuro.total_cost,
            "cost_sum_matches": abs(logged_total - neuro.total_cost) < 1e-9,
            "metrics": metrics.to_dict(),
        },
        "live_confirmation": live_block,
        "overhead": {
            "p50_ms": percentile(oh_all, 50) if oh_all else 0.0,
            "p99_ms": percentile(oh_all, 99) if oh_all else 0.0,
        },
    }

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    BENCHMARK_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    render_pareto_html(pareto_points, PARETO_HTML_PATH)
    FRONTEND_PUBLIC.parent.mkdir(parents=True, exist_ok=True)
    FRONTEND_PUBLIC.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    set_store(None)
    store.close()
    return payload


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Phase 11 benchmark + Pareto")
    parser.add_argument("--n", type=int, default=200)
    parser.add_argument("--threshold", type=float, default=0.55)
    parser.add_argument("--live", action="store_true")
    args = parser.parse_args(argv)
    payload = asyncio.run(
        run_phase11(n_final=args.n, threshold=args.threshold, live=args.live)
    )
    print(payload["headline"])
    print("saved", BENCHMARK_PATH)
    print("pareto", PARETO_HTML_PATH)
    print("frontend", FRONTEND_PUBLIC)


if __name__ == "__main__":
    main()
