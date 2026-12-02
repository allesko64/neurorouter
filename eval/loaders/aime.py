"""AIME 2024/2025 → EvalRow loader (maths group)."""

from __future__ import annotations

import json
from pathlib import Path

from eval.schema import EvalRow

RAW_DIR = Path(__file__).resolve().parents[1] / "raw" / "aime"


def _read_jsonl(path: Path) -> list[dict]:
    rows: list[dict] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _norm_answer(ans: object) -> str:
    s = str(ans).strip()
    # AIME answers are integers 000–999; keep canonical int string when possible.
    try:
        return str(int(s))
    except ValueError:
        return s


def load_aime(raw_dir: str | Path | None = None) -> list[EvalRow]:
    root = Path(raw_dir) if raw_dir else RAW_DIR
    out: list[EvalRow] = []

    aime2024 = root / "aime2024" / "aime.jsonl"
    if aime2024.exists():
        for row in _read_jsonl(aime2024):
            q = str(row.get("origin_prompt") or row.get("question") or "").strip()
            gold = _norm_answer(row.get("gold_answer") or row.get("answer"))
            idx = row.get("index", len(out))
            if not q or gold == "":
                continue
            out.append(
                EvalRow(
                    query_id=f"aime2024-{int(idx):03d}",
                    source="aime2024",
                    group="maths",
                    messages=[
                        {
                            "role": "user",
                            "content": (
                                q
                                + "\n\nWrite a brief solution. "
                                "Put the final integer answer alone on the last line."
                            ),
                        }
                    ],
                    gold=gold,
                    checker="exact",
                    meta={"year": 2024},
                )
            )

    for part, name in (("I", "aime2025-I.jsonl"), ("II", "aime2025-II.jsonl")):
        path = root / name
        if not path.exists():
            continue
        for i, row in enumerate(_read_jsonl(path)):
            q = str(row.get("question") or "").strip()
            gold = _norm_answer(row.get("answer"))
            if not q or gold == "":
                continue
            out.append(
                EvalRow(
                    query_id=f"aime2025-{part}-{i:02d}",
                    source="aime2025",
                    group="maths",
                    messages=[
                        {
                            "role": "user",
                            "content": (
                                q
                                + "\n\nWrite a brief solution. "
                                "Put the final integer answer alone on the last line."
                            ),
                        }
                    ],
                    gold=gold,
                    checker="exact",
                    meta={"year": 2025, "part": part},
                )
            )

    return out
