"""Stretch S3 — simulate ~300 uncertain requests and plot cost over time.

Uses recorded tier scores/costs (no live API). Risk-flagged rows stay on route 3.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from app.estimator.signals import Signals
from app.planner.bandit import (
    BanditConfig,
    compute_reward,
    observe_outcome,
    reset_bandit,
    set_bandit_config,
)
from app.planner.planner import plan
from app.planner.routes import ROUTE_LARGE, ROUTE_MEDIUM, ROUTE_SMALL
from bench.dataset import DATA_DIR, load_queries
from bench.record import load_recorded, recorded_path

ROUTE_TO_TIER = {
    ROUTE_SMALL: "small",
    ROUTE_MEDIUM: "medium",
    ROUTE_LARGE: "large",
}

OUT_DIR = Path(__file__).resolve().parent / "results"


@dataclass
class SimStep:
    i: int
    query_id: str
    risk: int
    rule: str
    route: int
    score: float
    cost_usd: float
    reward: float
    bandit: bool


def _signals(difficulty: float, risk: int) -> Signals:
    return Signals(
        difficulty=float(difficulty),
        domain="general",
        risk=int(risk),
        length=24,
        sensitive_data=0,
        top_features=[{"name": "difficulty", "contribution": float(difficulty)}],
    )


def _index_recorded(rows: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(str(r["query_id"]), str(r["tier"])): r for r in rows}


def _moving_avg(values: list[float], window: int) -> list[float]:
    if window <= 1:
        return list(values)
    out: list[float] = []
    acc = 0.0
    for i, v in enumerate(values):
        acc += v
        if i >= window:
            acc -= values[i - window]
            out.append(acc / window)
        else:
            out.append(acc / (i + 1))
    return out


def run_simulation(
    *,
    n: int = 300,
    enabled: bool = True,
    seed: int = 7,
    difficulty: float = 0.45,
    cost_weight: float = 0.5,
) -> dict[str, Any]:
    queries = load_queries(DATA_DIR / "all.jsonl")
    if len(queries) < n:
        raise RuntimeError(f"need >= {n} queries, found {len(queries)}")
    recorded = _index_recorded(load_recorded(recorded_path("tiers.jsonl")))
    if not recorded:
        raise RuntimeError("missing bench/recorded/tiers.jsonl")

    set_bandit_config(
        BanditConfig(
            enabled=enabled,
            state_path=None,
            cost_weight=cost_weight,
            cost_ref_usd=0.01,
            epsilon=0.12,
            seed=seed,
        ),
        reload_state=True,
    )
    reset_bandit(seed=seed)

    steps: list[SimStep] = []
    for i, row in enumerate(queries[:n]):
        risk = 1 if int(getattr(row, "risk_label", 0) or 0) == 1 else 0
        decision = plan(_signals(difficulty, risk), compute_budget=1.0)
        tier = ROUTE_TO_TIER[int(decision.route)]
        rec = recorded.get((row.id, tier))
        if rec is None:
            # Fallback: treat as zero-score expensive miss
            score, cost = 0.0, 0.01
        else:
            score = float(rec.get("score") or 0.0)
            cost = float(rec.get("cost_usd") or 0.0)

        reward = 0.0
        used_bandit = bool(decision.matched_signals.get("bandit"))
        if used_bandit:
            reward = observe_outcome(
                int(decision.route),
                quality=score,
                cost_usd=cost,
                persist=False,
            )
        else:
            reward = compute_reward(
                score, cost, cost_weight=cost_weight, cost_ref_usd=0.01
            )

        steps.append(
            SimStep(
                i=i,
                query_id=row.id,
                risk=risk,
                rule=decision.rule,
                route=int(decision.route),
                score=score,
                cost_usd=cost,
                reward=reward,
                bandit=used_bandit,
            )
        )

    costs = [s.cost_usd for s in steps]
    scores = [s.score for s in steps]
    early = costs[:50]
    late = costs[-50:]
    summary = {
        "n": n,
        "enabled": enabled,
        "mean_cost": sum(costs) / n,
        "mean_score": sum(scores) / n,
        "early_mean_cost": sum(early) / len(early),
        "late_mean_cost": sum(late) / len(late),
        "risk_rows": sum(1 for s in steps if s.risk == 1),
        "risk_route3": sum(
            1 for s in steps if s.risk == 1 and s.route == ROUTE_LARGE
        ),
        "bandit_decisions": sum(1 for s in steps if s.bandit),
        "route_share": {
            "1": sum(1 for s in steps if s.route == 1) / n,
            "2": sum(1 for s in steps if s.route == 2) / n,
            "3": sum(1 for s in steps if s.route == 3) / n,
        },
        "cost_ma50": _moving_avg(costs, 50),
    }
    return {"summary": summary, "steps": [asdict(s) for s in steps]}


def write_cost_plot(summary: dict[str, Any], out_html: Path) -> None:
    series = summary.get("cost_ma50") or []
    if not series:
        return
    width, height = 720, 280
    pad = 36
    n = len(series)
    lo = min(series)
    hi = max(series) or 1.0
    span = max(hi - lo, 1e-9)

    def xy(i: int, v: float) -> tuple[float, float]:
        x = pad + (width - 2 * pad) * (i / max(n - 1, 1))
        y = height - pad - (height - 2 * pad) * ((v - lo) / span)
        return x, y

    points = " ".join(f"{xy(i, v)[0]:.1f},{xy(i, v)[1]:.1f}" for i, v in enumerate(series))
    early = summary.get("early_mean_cost", 0.0)
    late = summary.get("late_mean_cost", 0.0)
    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><title>S3 bandit cost</title>
<style>
body {{ font-family: ui-sans-serif, system-ui, sans-serif; margin: 2rem; color: #0f172a; }}
.card {{ max-width: 760px; border: 1px solid #e2e8f0; border-radius: 16px; padding: 1.25rem; }}
svg {{ width: 100%; height: auto; background: #f8fafc; border-radius: 12px; }}
.meta {{ color: #64748b; font-size: 0.9rem; }}
</style></head><body>
<div class="card">
  <h1>Bandit cost over time</h1>
  <p class="meta">Moving average (window 50) · early mean ${early:.6f} → late mean ${late:.6f}</p>
  <svg viewBox="0 0 {width} {height}" role="img" aria-label="Cost moving average">
    <polyline fill="none" stroke="#2563eb" stroke-width="2.5" points="{points}" />
  </svg>
</div>
</body></html>
"""
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(html, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--n", type=int, default=300)
    parser.add_argument("--seed", type=int, default=7)
    parser.add_argument("--disable-bandit", action="store_true")
    parser.add_argument(
        "--out",
        type=Path,
        default=OUT_DIR / "bandit_sim.json",
    )
    args = parser.parse_args()

    result = run_simulation(
        n=args.n,
        enabled=not args.disable_bandit,
        seed=args.seed,
    )
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    write_cost_plot(result["summary"], args.out.with_suffix(".html"))
    s = result["summary"]
    print(
        json.dumps(
            {
                "out": str(args.out),
                "plot": str(args.out.with_suffix(".html")),
                "mean_cost": round(s["mean_cost"], 6),
                "early_mean_cost": round(s["early_mean_cost"], 6),
                "late_mean_cost": round(s["late_mean_cost"], 6),
                "mean_score": round(s["mean_score"], 4),
                "risk_floor_ok": s["risk_rows"] == s["risk_route3"],
                "bandit_decisions": s["bandit_decisions"],
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
