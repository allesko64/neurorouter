"""HumanEval → EvalRow loader (code group)."""

from __future__ import annotations

import json
from pathlib import Path

from eval.schema import EvalRow

RAW_DIR = Path(__file__).resolve().parents[1] / "raw" / "humaneval"
RAW_FILE = RAW_DIR / "HumanEval.jsonl"


def load_humaneval(raw_dir: str | Path | None = None) -> list[EvalRow]:
    root = Path(raw_dir) if raw_dir else RAW_DIR
    path = root / "HumanEval.jsonl"
    if not path.exists():
        raise FileNotFoundError(path)

    rows: list[EvalRow] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            task_id = str(obj["task_id"])  # e.g. HumanEval/0
            slug = task_id.replace("/", "-")
            prompt = str(obj["prompt"])
            entry = str(obj["entry_point"])
            test = str(obj["test"])
            content = (
                "Complete the following Python function. "
                "Return only valid Python code (the function body / full function).\n\n"
                + prompt
            )
            rows.append(
                EvalRow(
                    query_id=f"humaneval-{slug}",
                    source="humaneval",
                    group="code",
                    messages=[{"role": "user", "content": content}],
                    gold={
                        "prompt": prompt,
                        "test": test,
                        "entry_point": entry,
                        "canonical_solution": obj.get("canonical_solution"),
                    },
                    checker="unit_test",
                    meta={"task_id": task_id},
                )
            )
    return rows
