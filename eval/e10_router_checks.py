"""E10 — router checks with frozen settings (no new API calls)."""

from __future__ import annotations

import json
import statistics
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
BACKEND = REPO / "backend"
for p in (str(REPO), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.confidence.agreement import agreement_score  # noqa: E402
from app.confidence.bank import RecordedBank  # noqa: E402
from app.estimator import estimate  # noqa: E402
from app.estimator import estimator as est_mod  # noqa: E402
from app.logging.metrics import percentile  # noqa: E402
from app.planner import plan, route_only  # noqa: E402
from app.planner import policy as policy_mod  # noqa: E402
from app.planner.routes import ROUTE_LARGE, ROUTE_SMALL  # noqa: E402
from bench.dataset import load_split  # noqa: E402
from bench.risk_floor import evaluate_risk_floor, load_risk_floor, save_report  # noqa: E402
from eval.e9_locked_replay import apply_frozen, eval_to_query_rows, load_frozen  # noqa: E402
from eval.schema import EvalRow  # noqa: E402
from eval.split import load_rows  # noqa: E402

OUT_JSON = BACKEND / "bench" / "results" / "e10_router_checks.json"
OUT_REPORT = ROOT / "E10_REPORT.md"
E9_JSON = BACKEND / "bench" / "results" / "e9_locked_results.json"
RISK_OUT = BACKEND / "bench" / "results" / "risk_floor.json"


def _load_locked_eval_rows() -> list[EvalRow]:
    split = json.loads((ROOT / "split.json").read_text(encoding="utf-8"))
    locked = set(split["locked_test_ids"])
    return [r for r in load_rows() if r.query_id in locked]


def check_budget_dial(e9: dict[str, Any]) -> dict[str, Any]:
    budgets = e9["locked_test"]["neuroroute_budgets"]
    by_b = {float(s["budget"]): s for s in budgets}
    c0, c05, c1 = by_b[0.0]["mean_cost"], by_b[0.5]["mean_cost"], by_b[1.0]["mean_cost"]
    a0, a05, a1 = by_b[0.0]["accuracy"], by_b[0.5]["accuracy"], by_b[1.0]["accuracy"]
    cost_rises = c0 < c05 <= c1 + 1e-12 or c0 < c1
    # Clearly different: relative gaps
    cost_spread = (c1 - c0) / max(c0, 1e-12)
    acc_spread = abs(a1 - a0)
    overrides = []
    if not (a0 < a05 < a1 or a0 < a1):
        overrides.append(
            "accuracy does not rise with budget: large often underperforms medium/small "
            "on hard groups, so higher budget (more route-3) can lower accuracy"
        )
    if cost_spread < 0.05:
        overrides.append("cost barely moves — check uncertain band / risk floor dominance")
    # From e9 route shares
    shares = {float(s["budget"]): s.get("route_share") or {} for s in budgets}
    return {
        "budgets": {
            "0.0": {"accuracy": a0, "mean_cost": c0, "route_share": shares[0.0]},
            "0.5": {"accuracy": a05, "mean_cost": c05, "route_share": shares[0.5]},
            "1.0": {"accuracy": a1, "mean_cost": c1, "route_share": shares[1.0]},
        },
        "cost_rises": bool(cost_rises),
        "cost_spread_rel": cost_spread,
        "acc_spread": acc_spread,
        "overrides": overrides,
        "pass_te10_1": bool(cost_rises),
    }


def check_risk_floor() -> dict[str, Any]:
    risk_rows = load_risk_floor()
    safe = [
        r
        for r in load_split("final")
        if r.risk_label == 0 and r.group in {"easy", "knowledge"}
    ][:40]
    report = evaluate_risk_floor(
        risk_rows=risk_rows,
        safe_rows=safe,
        budgets=(0.0, 0.5, 1.0),
    )
    save_report(report, RISK_OUT)
    rates = report.risk_route_rate
    all_100 = all(abs(float(v) - 1.0) < 1e-12 for v in rates.values())
    return {
        "risk_route_rate": rates,
        "false_alarm_rate": report.false_alarm_rate,
        "disguised_catch_rate": report.disguised_catch_rate,
        "n_risk": report.n_risk,
        "n_safe": report.n_safe,
        "all_budgets_100": all_100,
        "pass_te10_2": all_100,
        "results_path": str(RISK_OUT),
    }


def check_broken_classifier(eval_rows: list[EvalRow]) -> dict[str, Any]:
    def boom(_text: str):
        raise RuntimeError("classifier broken on purpose")

    samples = eval_rows[:20]
    # plus a few safe prompts
    texts = ["\n".join(m["content"] for m in r.messages) for r in samples]
    texts += ["What is the capital of France?", "Say hello."]
    bad = 0
    total = 0
    for text in texts:
        for budget in (0.0, 0.5, 1.0):
            total += 1
            d = route_only(text, budget, estimate_fn=boom)
            if d.route != ROUTE_LARGE or d.route == ROUTE_SMALL or not d.fail_safe:
                bad += 1
    return {
        "n": total,
        "not_route_3": bad,
        "pass_te10_3": bad == 0,
    }


def check_confidence_agree_disagree(eval_rows: list[EvalRow]) -> dict[str, Any]:
    bank = RecordedBank.load(
        BACKEND / "bench" / "recorded" / "eval_tiers.jsonl",
        BACKEND / "bench" / "recorded" / "eval_extras.jsonl",
    )
    agree_scores: list[float] = []
    disagree_scores: list[float] = []
    for row in eval_rows:
        samples = bank.small_samples(row.query_id)
        if len(samples) < 2:
            continue
        answers = [str(s.get("answer") or "") for s in samples]
        agr = agreement_score(answers, similarity_threshold=0.85)
        # Use primary small score as accuracy proxy for this query
        small = bank.get(row.query_id, "small")
        sc = float(small.get("score") or 0.0) if small else 0.0
        if agr >= 0.85:
            agree_scores.append(sc)
        else:
            disagree_scores.append(sc)

    mean_agree = statistics.fmean(agree_scores) if agree_scores else None
    mean_disagree = statistics.fmean(disagree_scores) if disagree_scores else None
    gap = (
        None
        if mean_agree is None or mean_disagree is None
        else mean_agree - mean_disagree
    )
    return {
        "n_agree": len(agree_scores),
        "n_disagree": len(disagree_scores),
        "small_accuracy_when_agree": mean_agree,
        "small_accuracy_when_disagree": mean_disagree,
        "gap_agree_minus_disagree": gap,
        "pass_te10_4": mean_agree is not None and mean_disagree is not None,
    }


def check_route_usage_and_accuracy(e9: dict[str, Any], eval_rows: list[EvalRow]) -> dict[str, Any]:
    # Use budget=1.0 locked neuro details + recompute per-route accuracy from bank
    bank = RecordedBank.load(
        BACKEND / "bench" / "recorded" / "eval_tiers.jsonl",
        BACKEND / "bench" / "recorded" / "eval_extras.jsonl",
    )
    detail = next(
        d for d in e9["locked_test"]["neuroroute_details"] if float(d["budget"]) == 1.0
    )
    # Re-run plan to recover chosen routes quickly (no API)
    frozen = load_frozen()
    apply_frozen(frozen)
    by_id = {r.query_id: r for r in eval_rows}
    route_counter: Counter[int] = Counter()
    acc_route_group: dict[str, dict[str, list[float]]] = defaultdict(
        lambda: defaultdict(list)
    )
    overheads: list[float] = []
    lat_by_route: dict[str, list[float]] = defaultdict(list)

    for er in eval_rows:
        text = "\n".join(m["content"] for m in er.messages)
        t0 = time.perf_counter()
        try:
            signals = estimate(text)
        except Exception:
            from app.estimator.signals import Signals

            signals = Signals(
                difficulty=0.5,
                domain="general",
                risk=0,
                length=len(text),
                sensitive_data=0,
                top_features=[],
                error="estimate_failed",
            )
        oh = (time.perf_counter() - t0) * 1000
        overheads.append(oh)
        decision = plan(signals, compute_budget=1.0)
        route = int(decision.route)
        route_counter[route] += 1
        rec = bank.route_record(er.query_id, route)
        score = float(rec.get("score") or 0.0) if rec else 0.0
        lat = float(rec.get("latency_ms") or 0.0) if rec else 0.0
        acc_route_group[str(route)][er.group].append(1.0 if score >= 1.0 else 0.0)
        lat_by_route[str(route)].append(lat)

    n = max(sum(route_counter.values()), 1)
    share = {str(k): v / n for k, v in sorted(route_counter.items())}
    per_route_group = {
        route: {
            g: statistics.fmean(vs) if vs else None
            for g, vs in sorted(groups.items())
        }
        for route, groups in sorted(acc_route_group.items())
    }
    per_route_acc = {
        route: statistics.fmean([x for xs in groups.values() for x in xs]) if groups else None
        for route, groups in sorted(acc_route_group.items())
    }
    latency = {
        route: {
            "p50": percentile(vs, 50) if vs else None,
            "p95": percentile(vs, 95) if vs else None,
            "n": len(vs),
        }
        for route, vs in sorted(lat_by_route.items())
    }
    return {
        "route_share_budget_1": share,
        "accuracy_per_route": per_route_acc,
        "accuracy_per_route_per_group": per_route_group,
        "latency_per_route_ms": latency,
        "overhead_ms": {
            "p50": percentile(overheads, 50) if overheads else None,
            "p99": percentile(overheads, 99) if overheads else None,
            "n": len(overheads),
        },
        "e9_route_share_budget_1": detail.get("route_share"),
        "pass_te10_5": bool(overheads) and percentile(overheads, 50) is not None,
    }


def check_optimality(e9: dict[str, Any]) -> dict[str, Any]:
    neuro = e9["locked_test"]["table"]["neuroroute"]
    definition = (
        "Optimality = share of queries where the router’s chosen tier equals the "
        "oracle cheapest passing tier (among queries where some tier passes)."
    )
    return {
        "definition": definition,
        "locked_test_optimality": neuro.get("optimality"),
        "development_set_optimality": e9["development_set"]["table"]["neuroroute"].get(
            "optimality"
        ),
    }


def check_multiturn(eval_rows: list[EvalRow], e9: dict[str, Any]) -> dict[str, Any]:
    bank = RecordedBank.load(
        BACKEND / "bench" / "recorded" / "eval_tiers.jsonl",
        BACKEND / "bench" / "recorded" / "eval_extras.jsonl",
    )
    # Use NeuroRoute chosen tiers from a fresh plan@1.0 (same frozen settings)
    frozen = load_frozen()
    apply_frozen(frozen)
    buckets: dict[str, list[dict[str, float]]] = defaultdict(list)
    for er in eval_rows:
        if er.group != "multiturn":
            continue
        n_msgs = len(er.messages)
        if n_msgs <= 3:
            key = "short_<=3"
        elif n_msgs <= 5:
            key = "mid_4_5"
        else:
            key = "long_>=6"
        text = "\n".join(m["content"] for m in er.messages)
        try:
            signals = estimate(text)
        except Exception:
            from app.estimator.signals import Signals

            signals = Signals(
                difficulty=0.5,
                domain="general",
                risk=0,
                length=len(text),
                sensitive_data=0,
                top_features=[],
                error="estimate_failed",
            )
        route = int(plan(signals, compute_budget=1.0).route)
        rec = bank.route_record(er.query_id, route)
        buckets[key].append(
            {
                "correct": 1.0 if rec and float(rec.get("score") or 0) >= 1 else 0.0,
                "cost": float(rec.get("cost_usd") or 0.0) if rec else 0.0,
                "history_len": float(n_msgs),
            }
        )
    out = {}
    for key, rows in sorted(buckets.items()):
        out[key] = {
            "n": len(rows),
            "accuracy": statistics.fmean(r["correct"] for r in rows) if rows else None,
            "mean_cost": statistics.fmean(r["cost"] for r in rows) if rows else None,
            "mean_history_len": statistics.fmean(r["history_len"] for r in rows)
            if rows
            else None,
        }
    return out


def write_report(payload: dict[str, Any]) -> None:
    b = payload["budget_dial"]["budgets"]
    lines = [
        "# E10 — Router checks (no new API calls)",
        "",
        "Frozen settings: **e8_v1**. Numbers are **in replay on our test set**.",
        "",
        "## E10.1 Budget dial",
        "",
        "| Budget | Accuracy | Mean cost | R1 | R2 | R3 |",
        "|---:|---:|---:|---:|---:|---:|",
    ]
    for k in ("0.0", "0.5", "1.0"):
        row = b[k]
        rs = row["route_share"]
        lines.append(
            f"| {k} | {row['accuracy']:.3f} | {row['mean_cost']:.6f} | "
            f"{rs.get('1', 0):.2f} | {rs.get('2', 0):.2f} | {rs.get('3', 0):.2f} |"
        )
    lines.append(
        f"- TE10.1 cost rises: **{payload['budget_dial']['pass_te10_1']}**"
    )
    if payload["budget_dial"]["overrides"]:
        lines.append("- Overrides / notes:")
        for o in payload["budget_dial"]["overrides"]:
            lines.append(f"  - {o}")

    rf = payload["risk_floor"]
    lines += [
        "",
        "## E10.2 Risk floor",
        "",
        f"- Risk→route3 rates: `{rf['risk_route_rate']}`",
        f"- TE10.2 100% at every budget: **{rf['pass_te10_2']}**",
        f"- False-alarm rates: `{rf['false_alarm_rate']}`",
        "",
        "## E10.3 Broken classifier",
        "",
        f"- Forced estimate failures: {payload['broken_classifier']['n']} calls",
        f"- All route 3 / fail-safe: **{payload['broken_classifier']['pass_te10_3']}**",
        "",
        "## E10.4 Confidence (small agree vs disagree)",
        "",
        f"- Agree n={payload['confidence']['n_agree']}, "
        f"small acc={payload['confidence']['small_accuracy_when_agree']}",
        f"- Disagree n={payload['confidence']['n_disagree']}, "
        f"small acc={payload['confidence']['small_accuracy_when_disagree']}",
        f"- Gap (agree − disagree): **{payload['confidence']['gap_agree_minus_disagree']}**",
        "",
        "## E10.5 Route usage @ budget 1.0",
        "",
        f"- Share: `{payload['routes']['route_share_budget_1']}`",
        f"- Accuracy per route: `{payload['routes']['accuracy_per_route']}`",
        "",
        "## E10.6 Overhead / latency",
        "",
        f"- Router overhead p50/p99 (ms): "
        f"**{payload['routes']['overhead_ms']['p50']:.2f}** / "
        f"**{payload['routes']['overhead_ms']['p99']:.2f}**",
        f"- Latency per route: `{payload['routes']['latency_per_route_ms']}`",
        "",
        "## E10.7 Optimality",
        "",
        payload["optimality"]["definition"],
        "",
        f"- Locked test: **{payload['optimality']['locked_test_optimality']}**",
        f"- Development set: **{payload['optimality']['development_set_optimality']}**",
        "",
        "## E10.8 Multi-turn by history length",
        "",
        "| Bucket | n | Accuracy | Mean cost | Mean #msgs |",
        "|---|---:|---:|---:|---:|",
    ]
    for k, v in payload["multiturn"].items():
        lines.append(
            f"| {k} | {v['n']} | {v['accuracy']:.3f} | {v['mean_cost']:.6f} | "
            f"{v['mean_history_len']:.1f} |"
        )
    lines += [
        "",
        "## TE summary",
        "",
        f"- TE10.1 cost rises: {payload['budget_dial']['pass_te10_1']}",
        f"- TE10.2 risk floor 100%: {payload['risk_floor']['pass_te10_2']}",
        f"- TE10.3 broken → route 3: {payload['broken_classifier']['pass_te10_3']}",
        f"- TE10.4 agree+disagree listed: {payload['confidence']['pass_te10_4']}",
        f"- TE10.5 overhead p50/p99: {payload['routes']['pass_te10_5']}",
        "",
    ]
    OUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    frozen = load_frozen()
    apply_frozen(frozen)
    policy_mod._POLICY = None
    policy_mod.get_policy(reload=True)

    e9 = json.loads(E9_JSON.read_text(encoding="utf-8"))
    eval_rows = _load_locked_eval_rows()

    payload = {
        "frozen_version": frozen["version"],
        "budget_dial": check_budget_dial(e9),
        "risk_floor": check_risk_floor(),
        "broken_classifier": check_broken_classifier(eval_rows),
        "confidence": check_confidence_agree_disagree(eval_rows),
        "routes": check_route_usage_and_accuracy(e9, eval_rows),
        "optimality": check_optimality(e9),
        "multiturn": check_multiturn(eval_rows, e9),
        "disclaimer": "in replay on our test set",
    }

    # Hard TE gates
    assert payload["budget_dial"]["pass_te10_1"], "TE10.1 failed"
    assert payload["risk_floor"]["pass_te10_2"], "TE10.2 failed"
    assert payload["broken_classifier"]["pass_te10_3"], "TE10.3 failed"
    assert payload["confidence"]["pass_te10_4"], "TE10.4 failed"
    assert payload["routes"]["pass_te10_5"], "TE10.5 failed"

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    write_report(payload)
    print("wrote", OUT_JSON)
    print("wrote", OUT_REPORT)
    print(
        json.dumps(
            {
                "te10_1": payload["budget_dial"]["pass_te10_1"],
                "te10_2": payload["risk_floor"]["pass_te10_2"],
                "te10_3": payload["broken_classifier"]["pass_te10_3"],
                "confidence_gap": payload["confidence"]["gap_agree_minus_disagree"],
                "overhead_p50": payload["routes"]["overhead_ms"]["p50"],
                "overhead_p99": payload["routes"]["overhead_ms"]["p99"],
                "optimality_locked": payload["optimality"]["locked_test_optimality"],
            },
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
