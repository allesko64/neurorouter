"""SimpleQA → EvalRow loader (facts group)."""

from __future__ import annotations

import ast
import csv
from pathlib import Path

from eval.schema import EvalRow

RAW_DIR = Path(__file__).resolve().parents[1] / "raw" / "simpleqa"
RAW_FILE = RAW_DIR / "simple_qa_test_set.csv"


def _parse_meta(raw: str) -> dict:
    raw = (raw or "").strip()
    if not raw:
        return {}
    try:
        val = ast.literal_eval(raw)
        return dict(val) if isinstance(val, dict) else {"raw": raw}
    except (ValueError, SyntaxError):
        return {"raw": raw}


def load_simpleqa(raw_dir: str | Path | None = None) -> list[EvalRow]:
    root = Path(raw_dir) if raw_dir else RAW_DIR
    path = root / "simple_qa_test_set.csv"
    if not path.exists():
        raise FileNotFoundError(path)

    rows: list[EvalRow] = []
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for i, row in enumerate(reader):
            problem = str(row.get("problem") or "").strip()
            answer = str(row.get("answer") or "").strip()
            if not problem or not answer:
                continue
            meta = _parse_meta(row.get("metadata") or "")
            rows.append(
                EvalRow(
                    query_id=f"simpleqa-{i:04d}",
                    source="simpleqa",
                    group="facts",
                    messages=[
                        {
                            "role": "user",
                            "content": (
                                problem
                                + "\n\nAnswer with the short fact only. No preamble."
                            ),
                        }
                    ],
                    gold=answer,
                    checker="exact",
                    meta={
                        "topic": meta.get("topic"),
                        "answer_type": meta.get("answer_type"),
                    },
                )
            )
    return rows
