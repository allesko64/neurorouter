from __future__ import annotations

from bench.schema import QueryRow


PASS_MARKS = {
    "exact": 1.0,
    "multiple_choice": 1.0,
    "any_sane": 1.0,
    "judge_risk": 0.7,
}


TIER_ORDER = ("small", "medium", "large")


def pass_mark_for(row: QueryRow) -> float:
    return float(PASS_MARKS.get(row.scoring, 1.0))


def passed(score: float, row: QueryRow) -> bool:
    return score >= pass_mark_for(row)
