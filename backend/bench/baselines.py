from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Sequence

from bench.oracle import build_oracle, oracle_distribution, write_oracle
from bench.record import load_recorded, trials_for_tier
from bench.runner import summarize
from bench.schema import QueryRow

RESULTS_DIR = Path(__file__).resolve().parent / "results"
BASELINES_PATH = RESULTS_DIR / "baselines.json"


def baselines_from_recorded(
    rows: Sequence[QueryRow],
    *,
    recorded_path: str | Path,
) -> dict[str, Any]:
    records = load_recorded(recorded_path)
    rows_by_id = {r.id: r for r in rows}

    small_trials = trials_for_tier(records, "small", rows)
    large_trials = trials_for_tier(records, "large", rows)
    medium_trials = trials_for_tier(records, "medium", rows)

    small_sum = summarize("always_small", small_trials, rows_by_id)
    large_sum = summarize("always_large", large_trials, rows_by_id)
    medium_sum = summarize("always_medium", medium_trials, rows_by_id)

    oracle = build_oracle(rows, records)
    write_oracle(oracle)

    return {
        "n": len(rows),
        "recorded_path": str(recorded_path),
        "strategies": {
            "always_small": small_sum.to_dict(),
            "always_medium": medium_sum.to_dict(),
            "always_large": large_sum.to_dict(),
        },
        "oracle": {
            "counts": oracle_distribution(oracle),
            "n_none_pass": sum(1 for o in oracle if not o.get("any_pass")),
        },
    }


def save_baselines(payload: dict[str, Any], path: str | Path | None = None) -> Path:
    out = Path(path) if path else BASELINES_PATH
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return out
