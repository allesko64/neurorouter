from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any, Iterable, Sequence

from bench.runner import TrialResult
from bench.schema import QueryRow
from bench.strategies import call_tier

RECORDED_DIR = Path(__file__).resolve().parent / "recorded"
DEFAULT_TIERS = ("small", "medium", "large")


def recorded_path(name: str = "tiers.jsonl") -> Path:
    return RECORDED_DIR / name


def load_recorded(path: str | Path) -> list[dict[str, Any]]:
    path = Path(path)
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def trial_to_record(trial: TrialResult) -> dict[str, Any]:
    return {
        "query_id": trial.query_id,
        "tier": trial.tier,
        "answer": trial.answer,
        "score": trial.score,
        "tokens_in": trial.tokens_in,
        "tokens_out": trial.tokens_out,
        "cost_usd": trial.cost_usd,
        "latency_ms": trial.latency_ms,
        "model_name": trial.model_name,
        "error": trial.error,
        "group": trial.group,
    }


def existing_pairs(path: Path) -> set[tuple[str, str]]:
    return {(r["query_id"], r["tier"]) for r in load_recorded(path)}


async def record_tiers(
    rows: Sequence[QueryRow],
    *,
    path: str | Path | None = None,
    tiers: Iterable[str] = DEFAULT_TIERS,
    concurrency: int = 1,
    use_cache: bool = True,
    **call_opts: Any,
) -> Path:
    out = Path(path) if path else recorded_path()
    out.parent.mkdir(parents=True, exist_ok=True)
    done = existing_pairs(out)
    tier_list = list(tiers)
    sem = asyncio.Semaphore(max(1, concurrency))

    jobs: list[tuple[QueryRow, str]] = []
    for row in rows:
        for tier in tier_list:
            if (row.id, tier) not in done:
                jobs.append((row, tier))

    async def one(row: QueryRow, tier: str) -> dict[str, Any]:
        async with sem:
            trial = await call_tier(
                tier, row, use_cache=use_cache, **call_opts
            )
            return trial_to_record(trial)


    with out.open("a", encoding="utf-8") as f:
        for row, tier in jobs:
            rec = await one(row, tier)
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
            f.flush()
            done.add((row.id, tier))

    return out


def index_recorded(
    records: list[dict[str, Any]],
) -> dict[tuple[str, str], dict[str, Any]]:
    return {(r["query_id"], r["tier"]): r for r in records}


def trials_for_tier(
    records: list[dict[str, Any]],
    tier: str,
    rows: Sequence[QueryRow],
) -> list[TrialResult]:
    idx = index_recorded(records)
    trials: list[TrialResult] = []
    for row in rows:
        rec = idx.get((row.id, tier))
        if rec is None:
            raise KeyError(f"missing record for {row.id}/{tier}")
        trials.append(
            TrialResult(
                query_id=rec["query_id"],
                group=rec.get("group") or row.group,
                tier=rec["tier"],
                answer=rec.get("answer") or "",
                score=float(rec["score"]),
                tokens_in=int(rec.get("tokens_in") or 0),
                tokens_out=int(rec.get("tokens_out") or 0),
                cost_usd=float(rec.get("cost_usd") or 0.0),
                latency_ms=float(rec.get("latency_ms") or 0.0),
                model_name=str(rec.get("model_name") or ""),
                error=rec.get("error"),
            )
        )
    return trials
