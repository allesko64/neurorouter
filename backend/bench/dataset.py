from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

from bench.schema import QueryRow

DATA_DIR = Path(__file__).resolve().parent / "datasets"


def load_queries(path: str | Path) -> list[QueryRow]:
    path = Path(path)
    rows: list[QueryRow] = []
    with path.open(encoding="utf-8") as f:
        for line_no, line in enumerate(f, start=1):
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(QueryRow.from_dict(json.loads(line)))
            except Exception as exc:
                raise ValueError(f"{path}:{line_no}: {exc}") from exc
    return rows


def load_split(name: str, data_dir: str | Path | None = None) -> list[QueryRow]:
    root = Path(data_dir) if data_dir else DATA_DIR
    return load_queries(root / f"{name}.jsonl")


def summarize_groups(rows: list[QueryRow]) -> dict[str, int]:
    return dict(Counter(r.group for r in rows))


def assert_no_overlap(train: list[QueryRow], final: list[QueryRow]) -> None:
    train_ids = {r.id for r in train}
    final_ids = {r.id for r in final}
    train_texts = {r.text.strip().lower() for r in train}
    final_texts = {r.text.strip().lower() for r in final}
    id_overlap = train_ids & final_ids
    text_overlap = train_texts & final_texts
    if id_overlap:
        raise AssertionError(f"id overlap: {sorted(id_overlap)[:5]}")
    if text_overlap:
        raise AssertionError(f"text overlap ({len(text_overlap)}): sample={next(iter(text_overlap))[:80]}")
