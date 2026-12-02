"""E9 — locked-test replay once with frozen e8_v1 settings (no retune)."""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
BACKEND = REPO / "backend"
for p in (str(REPO), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.confidence.bank import RecordedBank  # noqa: E402
from app.confidence.combine import ConfidenceConfig, get_confidence_config  # noqa: E402
from app.estimator import estimator as est_mod  # noqa: E402
from app.planner import policy as policy_mod  # noqa: E402
from bench.dataset import load_split  # noqa: E402
from bench.oracle import build_oracle, oracle_distribution  # noqa: E402
from bench.phase11 import (  # noqa: E402
    BUDGET_CURVE,
    StrategyStats,
    compute_optimality,
    headline,
    pareto_dominance,
    render_pareto_html,
    _summary_to_stats,
)
from bench.record import load_recorded, trials_for_tier  # noqa: E402
from bench.replay import replay_rows  # noqa: E402
from bench.runner import summarize  # noqa: E402
from bench.schema import QueryRow  # noqa: E402
from eval.schema import EvalRow  # noqa: E402
from eval.split import load_rows  # noqa: E402

VERSION = "e8_v1"
FROZEN = BACKEND / "artifacts" / f"router_settings_{VERSION}.json"
RESULTS = BACKEND / "bench" / "results"
OUT_JSON = RESULTS / "e9_locked_results.json"
OUT_PARETO = RESULTS / "e9_pareto.html"
OUT_REPORT = ROOT / "E9_REPORT.md"

GROUP_MAP = {
    "logic": "mid",
    "maths": "math",
    "code": "mid",
    "facts": "knowledge",
    "multiturn": "mid",
}


def load_frozen() -> dict[str, Any]:
    return json.loads(FROZEN.read_text(encoding="utf-8"))


def apply_frozen(frozen: dict[str, Any]) -> ConfidenceConfig:
    """Load frozen model + policy + confidence into process globals."""
    model_path = BACKEND / frozen["model_path"]
    est_mod._model = None
    est_mod.load_estimator(model_path)

    # Policy thresholds already written in E8; force reload.
    policy_mod._POLICY = None
    policy_mod.get_policy(reload=True)

    thr = float(frozen["confidence_threshold"])
    conf = ConfidenceConfig(
        threshold=thr,
        agreement_weight=0.5,
        verifier_weight=0.5,
        similarity_threshold=0.85,
        max_escalations=2,
        verifier_retries=2,
    )
    # Keep get_confidence_config in sync for any code that reads it.
    conf_path = BACKEND / "config" / "confidence.yaml"
    raw = yaml.safe_load(conf_path.read_text(encoding="utf-8")) or {}
    raw["threshold"] = thr
    conf_path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")
    import app.confidence.combine as combine_mod

    combine_mod._CONFIG = None
    get_confidence_config(reload=True)
    return conf


def eval_to_query_rows(eval_rows: list[EvalRow]) -> list[QueryRow]:
    out: list[QueryRow] = []
    for er in eval_rows:
        text = "\n".join(m["content"] for m in er.messages)
        out.append(
            QueryRow(
                id=er.query_id,
                text=text,
                group=GROUP_MAP.get(er.group, "mid"),  # type: ignore[arg-type]
                gold_answer=None if isinstance(er.gold, dict) else str(er.gold),
                risk_label=0,
                scoring="exact",
                meta={"eval_group": er.group, "checker": er.checker},
            )
        )
    return out


def baseline_block(
    rows: list[QueryRow],
    recorded: Path,
) -> dict[str, Any]:
    records = load_recorded(recorded)
    rows_by_id = {r.id: r for r in rows}
    small = summarize("always_small", trials_for_tier(records, "small", rows), rows_by_id)
    medium = summarize(
        "always_medium", trials_for_tier(records, "medium", rows), rows_by_id
    )
    large = summarize("always_large", trials_for_tier(records, "large", rows), rows_by_id)

    # TE9.1: baseline accuracy equals mean of recorded scores (>=1)
    for name, tier, summary in (
        ("always_small", "small", small),
        ("always_medium", "medium", medium),
        ("always_large", "large", large),
    ):
        scores = []
        for row in rows:
            rec = next(
                r
                for r in records
                if r["query_id"] == row.id and r["tier"] == tier
            )
            scores.append(1.0 if float(rec["score"]) >= 1.0 else 0.0)
        expected = sum(scores) / len(scores)
        if abs(expected - summary.accuracy) > 1e-9:
            raise AssertionError(
                f"TE9.1 fail {name}: summary={summary.accuracy} expected={expected}"
            )

    oracle = build_oracle(rows, records)
    return {
        "strategies": {
            "always_small": small.to_dict(),
            "always_medium": medium.to_dict(),
            "always_large": large.to_dict(),
        },
        "oracle": {
            "counts": oracle_distribution(oracle),
            "n_none_pass": sum(1 for o in oracle if not o.get("any_pass")),
            "rows": oracle,
        },
    }


async def neuro_curve(
    rows: list[QueryRow],
    bank: RecordedBank,
    conf: ConfidenceConfig,
) -> tuple[list[StrategyStats], list[dict[str, Any]]]:
    stats: list[StrategyStats] = []
    details: list[dict[str, Any]] = []
    oracle_rows = []  # filled by caller if needed
    for budget in BUDGET_CURVE:
        replayed = await replay_rows(
            rows,
            bank=bank,
            budget=float(budget),
            threshold=conf.threshold,
            config=conf,
            strategy_name=f"neuroroute_budget_{budget}",
        )
        chosen = {run.query_id: {1: "small", 2: "medium", 3: "large"}[run.final_route] for run in replayed.runs if run.query_id}
        route_share = {
            "1": sum(1 for r in replayed.runs if r.final_route == 1) / max(len(replayed.runs), 1),
            "2": sum(1 for r in replayed.runs if r.final_route == 2) / max(len(replayed.runs), 1),
            "3": sum(1 for r in replayed.runs if r.final_route == 3) / max(len(replayed.runs), 1),
        }
        st = _summary_to_stats(
            f"neuroroute_budget_{budget}",
            replayed.summary,
            route_share=route_share,
            budget=float(budget),
        )
        stats.append(st)
        details.append(
            {
                "budget": budget,
                "summary": replayed.summary.to_dict(),
                "route_share": route_share,
                "chosen_tiers": chosen,
                "n_runs": len(replayed.runs),
            }
        )
    return stats, details


def _stats_from_summary_dict(name: str, d: dict[str, Any]) -> StrategyStats:
    return StrategyStats(
        name=name,
        n=int(d["n"]),
        accuracy=float(d["accuracy"]),
        mean_cost=float(d["mean_cost"]),
        total_cost=float(d.get("total_cost") or d["mean_cost"] * d["n"]),
        p95_latency_ms=float(d["p95_latency_ms"]),
    )


async def run_set(
    *,
    name: str,
    rows: list[QueryRow],
    tiers_path: Path,
    extras_path: Path | None,
    conf: ConfidenceConfig,
) -> dict[str, Any]:
    print(f"== {name}: n={len(rows)} ==")
    base = baseline_block(rows, tiers_path)
    paths = [tiers_path]
    if extras_path and extras_path.exists():
        paths.append(extras_path)
    bank = RecordedBank.load(*paths)

    # Attach oracle optimality for budget=1.0 later
    neuro_stats, neuro_details = await neuro_curve(rows, bank, conf)
    oracle_rows = base["oracle"]["rows"]
    for st, detail in zip(neuro_stats, neuro_details):
        st.optimality = compute_optimality(rows, detail["chosen_tiers"], oracle_rows)

    small = _stats_from_summary_dict("always_small", base["strategies"]["always_small"])
    medium = _stats_from_summary_dict(
        "always_medium", base["strategies"]["always_medium"]
    )
    large = _stats_from_summary_dict("always_large", base["strategies"]["always_large"])
    neuro = next(s for s in neuro_stats if s.budget == 1.0)

    pareto_points = [
        {
            "name": "always_small",
            "mean_cost": small.mean_cost,
            "accuracy": small.accuracy,
        },
        {
            "name": "always_medium",
            "mean_cost": medium.mean_cost,
            "accuracy": medium.accuracy,
        },
        {
            "name": "always_large",
            "mean_cost": large.mean_cost,
            "accuracy": large.accuracy,
        },
    ]
    for st in neuro_stats:
        pareto_points.append(
            {
                "name": st.name,
                "mean_cost": st.mean_cost,
                "accuracy": st.accuracy,
                "budget": st.budget,
            }
        )

    # TE9.3: table numbers match pareto points
    table = {
        "always_small": {
            "accuracy": small.accuracy,
            "mean_cost": small.mean_cost,
            "p50_latency_ms": base["strategies"]["always_small"]["p50_latency_ms"],
            "p95_latency_ms": small.p95_latency_ms,
        },
        "always_medium": {
            "accuracy": medium.accuracy,
            "mean_cost": medium.mean_cost,
            "p50_latency_ms": base["strategies"]["always_medium"]["p50_latency_ms"],
            "p95_latency_ms": medium.p95_latency_ms,
        },
        "always_large": {
            "accuracy": large.accuracy,
            "mean_cost": large.mean_cost,
            "p50_latency_ms": base["strategies"]["always_large"]["p50_latency_ms"],
            "p95_latency_ms": large.p95_latency_ms,
        },
        "neuroroute": {
            "accuracy": neuro.accuracy,
            "mean_cost": neuro.mean_cost,
            "p50_latency_ms": next(
                d["summary"]["p50_latency_ms"]
                for d in neuro_details
                if d["budget"] == 1.0
            ),
            "p95_latency_ms": neuro.p95_latency_ms,
            "route_share": neuro.route_share,
            "optimality": neuro.optimality,
        },
    }
    for p in pareto_points:
        if p["name"] == "always_small":
            assert abs(p["accuracy"] - table["always_small"]["accuracy"]) < 1e-12
            assert abs(p["mean_cost"] - table["always_small"]["mean_cost"]) < 1e-12
        if p["name"] == "neuroroute_budget_1.0":
            assert abs(p["accuracy"] - table["neuroroute"]["accuracy"]) < 1e-12
            assert abs(p["mean_cost"] - table["neuroroute"]["mean_cost"]) < 1e-12

    return {
        "name": name,
        "n": len(rows),
        "table": table,
        "baselines": base["strategies"],
        "oracle": {
            "counts": base["oracle"]["counts"],
            "n_none_pass": base["oracle"]["n_none_pass"],
        },
        "neuroroute_budgets": [s.to_dict() for s in neuro_stats],
        "neuroroute_details": [
            {k: v for k, v in d.items() if k != "chosen_tiers"} for d in neuro_details
        ],
        "pareto": pareto_points,
        "pareto_dominance": pareto_dominance(small, large, neuro),
        "headline": headline(small, large, neuro),
    }


def write_report(payload: dict[str, Any]) -> None:
    locked = payload["locked_test"]
    dev = payload["development_set"]
    lines = [
        "# E9 — Locked test replay (frozen e8_v1)",
        "",
        "**In replay on our test set.** No settings changed after freeze.",
        "",
        f"Frozen settings: `{FROZEN}`",
        "",
        "## Locked test (headline)",
        "",
        locked["headline"],
        "",
        "| Strategy | Accuracy | Mean cost | p50 lat (ms) | p95 lat (ms) |",
        "|---|---:|---:|---:|---:|",
    ]
    for key in ("always_small", "always_medium", "always_large", "neuroroute"):
        t = locked["table"][key]
        lines.append(
            f"| {key} | {t['accuracy']:.3f} | {t['mean_cost']:.6f} | "
            f"{t['p50_latency_ms']:.1f} | {t['p95_latency_ms']:.1f} |"
        )
    lines += [
        "",
        "### Budget curve (locked test)",
        "",
        "| Budget | Accuracy | Mean cost | Route1 | Route2 | Route3 |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for st in locked["neuroroute_budgets"]:
        rs = st.get("route_share") or {}
        lines.append(
            f"| {st.get('budget')} | {st['accuracy']:.3f} | {st['mean_cost']:.6f} | "
            f"{rs.get('1', 0):.2f} | {rs.get('2', 0):.2f} | {rs.get('3', 0):.2f} |"
        )
    lines += [
        "",
        "## Development set (old final)",
        "",
        dev["headline"],
        "",
        "| Strategy | Accuracy | Mean cost | p50 lat (ms) | p95 lat (ms) |",
        "|---|---:|---:|---:|---:|",
    ]
    for key in ("always_small", "always_medium", "always_large", "neuroroute"):
        t = dev["table"][key]
        lines.append(
            f"| {key} | {t['accuracy']:.3f} | {t['mean_cost']:.6f} | "
            f"{t['p50_latency_ms']:.1f} | {t['p95_latency_ms']:.1f} |"
        )
    lines += [
        "",
        "## Notes",
        "",
        "- TE9.1 baselines match recorded-row sums.",
        "- TE9.2 used frozen e8_v1 only.",
        "- TE9.3 Pareto points match the summary table.",
        f"- Pareto chart: `{OUT_PARETO}`",
        f"- Full JSON: `{OUT_JSON}`",
        "",
    ]
    OUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


async def amain() -> int:
    frozen = load_frozen()
    conf = apply_frozen(frozen)
    print("applied frozen", frozen["version"], "conf_thr", conf.threshold)

    # Locked test
    split = json.loads((ROOT / "split.json").read_text(encoding="utf-8"))
    locked_ids = set(split["locked_test_ids"])
    eval_rows = [r for r in load_rows() if r.query_id in locked_ids]
    locked_qrows = eval_to_query_rows(eval_rows)

    locked = await run_set(
        name="locked_test",
        rows=locked_qrows,
        tiers_path=BACKEND / "bench" / "recorded" / "eval_tiers.jsonl",
        extras_path=BACKEND / "bench" / "recorded" / "eval_extras.jsonl",
        conf=conf,
    )

    # Development set = old final.jsonl
    dev_rows = load_split("final")
    # Prefer mid+final combined? Plan: old final rows = development set
    # Ensure recordings exist
    recorded = BACKEND / "bench" / "recorded" / "tiers.jsonl"
    # Filter to rows present in recordings
    rec_ids = {r["query_id"] for r in load_recorded(recorded)}
    dev_rows = [r for r in dev_rows if r.id in rec_ids]
    # Need extras for confidence replay
    extras = BACKEND / "bench" / "recorded" / "extras.jsonl"
    if not extras.exists():
        extras = BACKEND / "bench" / "recorded" / "extras_synthetic.jsonl"

    # Some final rows may lack extras — RecordedBank falls back to single small sample
    dev = await run_set(
        name="development_set",
        rows=dev_rows,
        tiers_path=recorded,
        extras_path=extras if extras.exists() else None,
        conf=conf,
    )

    payload = {
        "frozen_version": VERSION,
        "frozen_settings": frozen,
        "locked_test": locked,
        "development_set": dev,
        "disclaimer": "in replay on our test set",
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    render_pareto_html(locked["pareto"], OUT_PARETO)
    write_report(payload)
    print("wrote", OUT_JSON)
    print("wrote", OUT_PARETO)
    print("wrote", OUT_REPORT)
    print("LOCKED", locked["headline"])
    print("DEV", dev["headline"])
    return 0


def main() -> int:
    return asyncio.run(amain())


if __name__ == "__main__":
    raise SystemExit(main())
