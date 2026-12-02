from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from typing import Any, Sequence

from app.logging.store import RequestStore


def percentile(values: Sequence[float], p: float) -> float:
    if not values:
        return 0.0
    if len(values) == 1:
        return float(values[0])
    ordered = sorted(float(v) for v in values)
    if p <= 0:
        return ordered[0]
    if p >= 100:
        return ordered[-1]
    k = (len(ordered) - 1) * (p / 100.0)
    f = int(k)
    c = min(f + 1, len(ordered) - 1)
    if f == c:
        return ordered[f]
    return ordered[f] + (ordered[c] - ordered[f]) * (k - f)


@dataclass
class MetricsSnapshot:
    n: int
    mean_cost: float
    p50_latency_ms: float
    p95_latency_ms: float
    p50_overhead_ms: float
    p99_overhead_ms: float
    route_share: dict[str, float]
    route_counts: dict[str, int]
    error_count: int

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def compute_metrics(store: RequestStore) -> MetricsSnapshot:
    rows = store.list_all()
    n = len(rows)
    if n == 0:
        return MetricsSnapshot(
            n=0,
            mean_cost=0.0,
            p50_latency_ms=0.0,
            p95_latency_ms=0.0,
            p50_overhead_ms=0.0,
            p99_overhead_ms=0.0,
            route_share={},
            route_counts={},
            error_count=0,
        )

    costs = [r.cost_usd for r in rows]
    lats = [r.latency_ms for r in rows]
    overs = [r.overhead_ms for r in rows]
    route_counter: Counter[str] = Counter()
    errors = 0
    for r in rows:
        key = str(r.route_chosen) if r.route_chosen is not None else "none"
        route_counter[key] += 1
        if r.error:
            errors += 1

    share = {k: v / n for k, v in sorted(route_counter.items())}
    return MetricsSnapshot(
        n=n,
        mean_cost=sum(costs) / n,
        p50_latency_ms=percentile(lats, 50),
        p95_latency_ms=percentile(lats, 95),
        p50_overhead_ms=percentile(overs, 50),
        p99_overhead_ms=percentile(overs, 99),
        route_share=share,
        route_counts=dict(sorted(route_counter.items())),
        error_count=errors,
    )
