"""Run a user CSV through NeuroRoute and write results (Phase 16.5)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

from neuroroute.router import NeuroRoute


def _read_prompts(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames:
            raise ValueError(f"empty CSV: {path}")
        fields = {name.lower(): name for name in reader.fieldnames}
        prompt_key = (
            fields.get("prompt")
            or fields.get("text")
            or fields.get("query")
            or reader.fieldnames[0]
        )
        rows: list[dict[str, str]] = []
        for i, row in enumerate(reader):
            text = (row.get(prompt_key) or "").strip()
            if not text:
                continue
            rows.append({"id": str(row.get("id") or f"row-{i+1}"), "prompt": text})
        if not rows:
            raise ValueError(f"no prompts found in {path}")
        return rows


async def run_bench_async(
    router: NeuroRoute,
    csv_path: Path,
    *,
    budget: float | None = None,
    limit: int | None = None,
    provider: Any | None = None,
) -> list[dict[str, Any]]:
    rows = _read_prompts(csv_path)
    if limit is not None:
        rows = rows[: max(0, int(limit))]
    out: list[dict[str, Any]] = []
    for row in rows:
        result = await router.arun(
            row["prompt"], budget=budget, provider=provider, query_id=row["id"]
        )
        out.append(
            {
                "id": row["id"],
                "prompt": row["prompt"],
                "answer": result.answer,
                "route": result.route,
                "cost": result.cost,
                "latency_ms": result.latency_ms,
                "confidence": result.confidence,
                "reason": result.reason,
            }
        )
    return out


def write_jsonl(path: Path, rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
