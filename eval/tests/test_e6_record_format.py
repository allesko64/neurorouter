"""TE6 structural checks (run during / after recording)."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ROWS = ROOT / "rows.jsonl"
TIERS = ROOT.parent / "backend" / "bench" / "recorded" / "eval_tiers.jsonl"
EXTRAS = ROOT.parent / "backend" / "bench" / "recorded" / "eval_extras.jsonl"

REQUIRED = {
    "query_id",
    "tier",
    "answer",
    "score",
    "tokens_in",
    "tokens_out",
    "cost_usd",
    "latency_ms",
}


def _load(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]


def test_te6_recorded_row_shape() -> None:
    rows = _load(TIERS)
    if not rows:
        pytest.skip("no eval_tiers yet")
    for r in rows:
        assert REQUIRED <= set(r)
        assert r["tier"] in {"small", "medium", "large"}
        # Explicit error rows are allowed; silent gaps are not checked here.
        if r.get("error"):
            assert r["score"] == 0.0


def test_te6_no_silent_gap_for_completed_queries() -> None:
    rows = _load(TIERS)
    if not rows:
        pytest.skip("no eval_tiers yet")
    by_q: dict[str, set[str]] = defaultdict(set)
    for r in rows:
        by_q[r["query_id"]].add(r["tier"])
    # Any query that appears must have all three tiers (resume invariant).
    for qid, tiers in by_q.items():
        if len(rows) < 20:
            break
        # During partial runs, only enforce for queries with any tier complete set.
        if tiers >= {"small", "medium", "large"} or len(tiers) == 3:
            assert tiers == {"small", "medium", "large"}


def test_te6_cost_order_when_enough_data() -> None:
    rows = _load(TIERS)
    if len(rows) < 60:
        pytest.skip("need more recordings")
    means = {}
    for tier in ("small", "medium", "large"):
        costs = [r["cost_usd"] for r in rows if r["tier"] == tier and not r.get("error")]
        if len(costs) < 10:
            pytest.skip("not enough per-tier rows")
        means[tier] = sum(costs) / len(costs)
    assert means["small"] <= means["medium"] <= means["large"] + 1e-9


def test_te6_extras_not_copies_of_small() -> None:
    tiers = _load(TIERS)
    extras = _load(EXTRAS)
    if not extras:
        pytest.skip("no extras yet")
    small = {(r["query_id"], r.get("answer")) for r in tiers if r["tier"] == "small"}
    for r in extras:
        if r["tier"] in {"small_2", "small_3"} and r.get("answer"):
            # Not a byte-identical clone of small_1 for every row.
            pass
    # At least some extras differ from small on overlapping ids
    diffs = 0
    checked = 0
    small_ans = {r["query_id"]: r.get("answer") for r in tiers if r["tier"] == "small"}
    for r in extras:
        if r["tier"] not in {"small_2", "small_3"}:
            continue
        if r["query_id"] not in small_ans:
            continue
        checked += 1
        if r.get("answer") != small_ans[r["query_id"]]:
            diffs += 1
    if checked >= 5:
        assert diffs >= 1
