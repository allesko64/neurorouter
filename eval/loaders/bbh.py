"""BBH → EvalRow loader (logic group)."""

from __future__ import annotations

import json
from pathlib import Path

from eval.schema import EvalRow

RAW_DIR = Path(__file__).resolve().parents[1] / "raw" / "bbh"

# Hard logic-leaning BBH tasks (exact-match targets).
TASKS = (
    "boolean_expressions",
    "logical_deduction_three_objects",
    "logical_deduction_five_objects",
    "logical_deduction_seven_objects",
    "tracking_shuffled_objects_three_objects",
    "tracking_shuffled_objects_five_objects",
    "web_of_lies",
    "formal_fallacies",
    "navigate",
    "temporal_sequences",
    "date_understanding",
)


def _load_task(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and "examples" in data:
        return list(data["examples"])
    if isinstance(data, list):
        return data
    raise ValueError(f"unrecognised BBH shape: {path}")


def load_bbh(raw_dir: str | Path | None = None) -> list[EvalRow]:
    root = Path(raw_dir) if raw_dir else RAW_DIR
    rows: list[EvalRow] = []
    for task in TASKS:
        path = root / f"{task}.json"
        if not path.exists():
            raise FileNotFoundError(path)
        for i, ex in enumerate(_load_task(path)):
            inp = str(ex["input"]).strip()
            target = str(ex["target"]).strip()
            if not inp or not target:
                continue
            rows.append(
                EvalRow(
                    query_id=f"bbh-{task}-{i:03d}",
                    source="bbh",
                    group="logic",
                    messages=[{"role": "user", "content": inp}],
                    gold=target,
                    checker="exact",
                    meta={"bbh_task": task},
                )
            )
    return rows
