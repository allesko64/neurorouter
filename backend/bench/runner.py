from __future__ import annotations

import asyncio
import statistics
from collections import defaultdict
from dataclasses import asdict, dataclass, field
from typing import Any, Awaitable, Callable, Sequence

from bench.pass_marks import passed
from bench.schema import QueryRow
from bench.scoring import score_answer

StrategyFn = Callable[[QueryRow], Awaitable["TrialResult"]]


@dataclass
class TrialResult:
    query_id: str
    group: str
    tier: str
    answer: str
    score: float
    tokens_in: int
    tokens_out: int
    cost_usd: float
    latency_ms: float
    model_name: str = ""
    error: str | None = None

    @property
    def ok_pass(self) -> bool:

        return self.score >= 1.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BenchSummary:
    strategy: str
    n: int
    accuracy: float
    mean_score: float
    mean_cost: float
    p50_latency_ms: float
    p95_latency_ms: float
    per_group_accuracy: dict[str, float] = field(default_factory=dict)
    total_cost: float = 0.0
    errors: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return values[0]
    ordered = sorted(values)
    k = (len(ordered) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(ordered) - 1)
    if f == c:
        return ordered[f]
    return ordered[f] + (ordered[c] - ordered[f]) * (k - f)


def summarize(
    strategy: str,
    trials: Sequence[TrialResult],
    rows_by_id: dict[str, QueryRow] | None = None,
) -> BenchSummary:
    if not trials:
        return BenchSummary(
            strategy=strategy,
            n=0,
            accuracy=0.0,
            mean_score=0.0,
            mean_cost=0.0,
            p50_latency_ms=0.0,
            p95_latency_ms=0.0,
        )

    scores = [t.score for t in trials]
    costs = [t.cost_usd for t in trials]
    lats = [t.latency_ms for t in trials]

    if rows_by_id is not None:
        binaries = [
            1.0 if passed(t.score, rows_by_id[t.query_id]) else 0.0 for t in trials
        ]
    else:

        binaries = [1.0 if t.score >= 1.0 else 0.0 for t in trials]

    by_group: dict[str, list[float]] = defaultdict(list)
    for t, b in zip(trials, binaries):
        by_group[t.group].append(b)

    return BenchSummary(
        strategy=strategy,
        n=len(trials),
        accuracy=statistics.fmean(binaries),
        mean_score=statistics.fmean(scores),
        mean_cost=statistics.fmean(costs),
        p50_latency_ms=_percentile(lats, 50),
        p95_latency_ms=_percentile(lats, 95),
        per_group_accuracy={g: statistics.fmean(vs) for g, vs in sorted(by_group.items())},
        total_cost=sum(costs),
        errors=sum(1 for t in trials if t.error),
    )


async def run_benchmark(
    strategy_name: str,
    strategy: StrategyFn,
    rows: Sequence[QueryRow],
    *,
    concurrency: int = 1,
) -> tuple[BenchSummary, list[TrialResult]]:
    sem = asyncio.Semaphore(max(1, concurrency))
    trials: list[TrialResult] = []

    async def one(row: QueryRow) -> TrialResult:
        async with sem:
            return await strategy(row)

    results = await asyncio.gather(*(one(r) for r in rows))
    trials = list(results)
    rows_by_id = {r.id: r for r in rows}
    return summarize(strategy_name, trials, rows_by_id), trials
