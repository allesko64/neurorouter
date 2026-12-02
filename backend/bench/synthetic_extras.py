from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable, Sequence

from bench.pass_marks import pass_mark_for
from bench.record import load_recorded, recorded_path
from bench.schema import QueryRow


def _verifier_score(task_score: float, row: QueryRow) -> float:
    mark = pass_mark_for(row)
    if task_score >= mark:
        return min(1.0, 0.75 + 0.25 * min(1.0, task_score))
    return max(0.0, 0.35 * float(task_score))


def build_synthetic_extras(
    rows: Sequence[QueryRow],
    *,
    tiers_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    records = load_recorded(tiers_path or recorded_path("tiers.jsonl"))
    by_qt = {(r["query_id"], r["tier"]): r for r in records}
    out: list[dict[str, Any]] = []

    for row in rows:
        small = by_qt.get((row.id, "small"))
        medium = by_qt.get((row.id, "medium"))
        large = by_qt.get((row.id, "large"))
        if small is None:
            continue

        for suffix in ("small_2", "small_3"):
            clone = dict(small)
            clone["tier"] = suffix
            out.append(clone)

        if medium is not None:
            rag = dict(medium)
            rag["tier"] = "medium_rag"
            out.append(rag)

        for tier_name, rec in (
            ("small", small),
            ("medium", medium),
            ("medium_rag", medium),
            ("large", large),
        ):
            if rec is None:
                continue
            score = float(rec.get("score") or 0.0)
            v = _verifier_score(score, row)
            out.append(
                {
                    "query_id": row.id,
                    "tier": f"verifier_{tier_name}",
                    "answer": f"synthetic verifier for {tier_name}",
                    "score": v,
                    "verifier_score": v,
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "cost_usd": 0.0,
                    "latency_ms": 0.0,
                    "model_name": "synthetic-verifier",
                    "error": None,
                    "group": row.group,
                    "reason": "derived from recorded task score",
                }
            )
    return out


def write_extras(
    rows: Iterable[dict[str, Any]],
    path: str | Path | None = None,
) -> Path:
    out = Path(path) if path else recorded_path("extras.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    return out
