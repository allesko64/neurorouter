from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any, Sequence

from bench.pass_marks import TIER_ORDER, pass_mark_for, passed
from bench.record import index_recorded, load_recorded
from bench.schema import QueryRow

ORACLE_PATH = Path(__file__).resolve().parent / "recorded" / "oracle.jsonl"


def oracle_for_query(
    row: QueryRow,
    scores_by_tier: dict[str, float],
) -> dict[str, Any]:
    mark = pass_mark_for(row)
    chosen = "large"
    for tier in TIER_ORDER:
        if tier in scores_by_tier and scores_by_tier[tier] >= mark:
            chosen = tier
            break
    return {
        "query_id": row.id,
        "group": row.group,
        "oracle_tier": chosen,
        "pass_mark": mark,
        "scores": {t: scores_by_tier.get(t) for t in TIER_ORDER},
        "any_pass": any(
            scores_by_tier.get(t) is not None and scores_by_tier[t] >= mark
            for t in TIER_ORDER
        ),
    }


def build_oracle(
    rows: Sequence[QueryRow],
    records: list[dict[str, Any]] | None = None,
    *,
    recorded_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    if records is None:
        records = load_recorded(recorded_path) if recorded_path else load_recorded(
            Path(__file__).resolve().parent / "recorded" / "tiers.jsonl"
        )
    idx = index_recorded(records)
    out: list[dict[str, Any]] = []
    for row in rows:
        scores: dict[str, float] = {}
        for tier in TIER_ORDER:
            rec = idx.get((row.id, tier))
            if rec is None:
                raise KeyError(f"missing record for oracle: {row.id}/{tier}")
            scores[tier] = float(rec["score"])
        out.append(oracle_for_query(row, scores))
    return out


def write_oracle(labels: list[dict[str, Any]], path: str | Path | None = None) -> Path:
    out = Path(path) if path else ORACLE_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for row in labels:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return out


def oracle_distribution(labels: list[dict[str, Any]]) -> dict[str, int]:
    return dict(Counter(r["oracle_tier"] for r in labels))


def print_oracle_stats(labels: list[dict[str, Any]]) -> None:
    dist = oracle_distribution(labels)
    print("Oracle tier counts:")
    for tier in TIER_ORDER:
        print(f"  {tier:8s} {dist.get(tier, 0)}")
    n_fail = sum(1 for r in labels if not r.get("any_pass"))
    print(f"  none pass: {n_fail}")
