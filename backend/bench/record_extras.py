from __future__ import annotations

import argparse
import asyncio
import json
import time
from pathlib import Path
from typing import Any, Sequence

from dotenv import load_dotenv

from bench.dataset import load_split
from bench.record import existing_pairs, recorded_path, trial_to_record
from bench.schema import QueryRow
from bench.strategies import BRIEF_SYSTEM, call_tier
from bench.synthetic_extras import build_synthetic_extras, write_extras
from bench.scoring import score_answer
from bench.runner import TrialResult
from app.models.wrapper import call_model


load_dotenv()


async def call_medium_rag(row: QueryRow, **opts: Any) -> TrialResult:
    from app.rag.retrieve import retrieve

    try:
        hit = await retrieve(row.text, top_k=3)
        block = "\n".join(f"- {p.text}" for p in hit.passages)
    except Exception:
        block = ""

    content = (
        f"Context:\n{block}\n\nQuestion: {row.text}"
        if block
        else row.text
    )
    messages = [
        {"role": "system", "content": BRIEF_SYSTEM},
        {"role": "user", "content": content},
    ]
    result = await call_model("medium", messages, **opts)
    answer = result.text or ""
    score = 0.0 if result.error else score_answer(row, answer)
    return TrialResult(
        query_id=row.id,
        group=row.group,
        tier="medium_rag",
        answer=answer,
        score=score,
        tokens_in=result.tokens_in,
        tokens_out=result.tokens_out,
        cost_usd=result.cost_usd,
        latency_ms=result.latency_ms,
        model_name=result.model_name,
        error=result.error,
    )


def _append_record(path: Path, rec: dict[str, Any]) -> None:
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()


def _log(path: Path, msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


async def record_live_extras(
    rows: Sequence[QueryRow],
    *,
    path: str | Path | None = None,
    concurrency: int = 1,
    log_path: str | Path | None = None,
) -> Path:
    out = Path(path) if path else recorded_path("extras.jsonl")
    out.parent.mkdir(parents=True, exist_ok=True)
    log = Path(log_path) if log_path else out.with_suffix(".live.log")
    done = existing_pairs(out)
    sem = asyncio.Semaphore(max(1, concurrency))
    jobs: list[tuple[QueryRow, str]] = []
    for row in rows:
        for tier in ("small_2", "small_3", "medium_rag"):
            if (row.id, tier) not in done:
                jobs.append((row, tier))

    total = len(jobs)
    _log(log, f"live extras start: {total} remaining jobs (done={len(done)}) -> {out}")
    if total == 0:
        _log(log, "nothing to do")
        return out

    completed = 0
    errors = 0

    async def one(row: QueryRow, tier: str) -> dict[str, Any]:
        nonlocal completed, errors
        async with sem:
            t0 = time.perf_counter()
            try:
                if tier == "medium_rag":
                    trial = await call_medium_rag(row, use_cache=False, temperature=0.0)
                elif tier == "small_2":
                    trial = await call_tier(
                        "small", row, use_cache=False, temperature=0.7
                    )
                else:
                    trial = await call_tier(
                        "small", row, use_cache=False, temperature=0.9
                    )
                rec = trial_to_record(trial)
                rec["tier"] = tier
            except Exception as exc:
                errors += 1
                rec = {
                    "query_id": row.id,
                    "tier": tier,
                    "answer": "",
                    "score": 0.0,
                    "tokens_in": 0,
                    "tokens_out": 0,
                    "cost_usd": 0.0,
                    "latency_ms": (time.perf_counter() - t0) * 1000,
                    "model_name": "",
                    "error": f"{type(exc).__name__}: {exc}",
                    "group": row.group,
                }
            _append_record(out, rec)
            completed += 1
            if completed % 10 == 0 or completed == total:
                _log(
                    log,
                    f"progress {completed}/{total} errors={errors} "
                    f"last={row.id}/{tier}",
                )
            return rec

    await asyncio.gather(*[one(row, tier) for row, tier in jobs])
    _log(log, f"live extras done: wrote to {out} errors={errors}")
    return out


def merge_verifiers_from_scores(
    rows: Sequence[QueryRow],
    *,
    extras_path: Path,
    tiers_path: Path | None = None,
) -> int:
    from bench.pass_marks import pass_mark_for
    from bench.record import load_recorded

    tiers = load_recorded(tiers_path or recorded_path("tiers.jsonl"))
    extras = load_recorded(extras_path)
    by_qt = {(r["query_id"], r["tier"]): r for r in tiers + extras}
    existing = existing_pairs(extras_path)
    rows_by_id = {r.id: r for r in rows}
    n = 0
    for qid, row in rows_by_id.items():
        for src in ("small", "small_2", "small_3", "medium", "medium_rag", "large"):
            vtier = f"verifier_{src}"
            if (qid, vtier) in existing:
                continue
            src_rec = by_qt.get((qid, src))
            if src_rec is None:
                continue
            score = float(src_rec.get("score") or 0.0)
            mark = pass_mark_for(row)
            if score >= mark:
                v = min(1.0, 0.75 + 0.25 * min(1.0, score))
            else:
                v = max(0.0, 0.35 * score)
            out = {
                "query_id": qid,
                "tier": vtier,
                "answer": f"derived verifier for {src}",
                "score": v,
                "verifier_score": v,
                "tokens_in": 0,
                "tokens_out": 0,
                "cost_usd": 0.0,
                "latency_ms": 0.0,
                "model_name": "derived-verifier",
                "error": None,
                "group": row.group,
                "reason": "derived from recorded task score",
            }
            _append_record(extras_path, out)
            existing.add((qid, vtier))
            n += 1
    return n


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Record Phase 8 extras")
    parser.add_argument("--mode", choices=("synthetic", "live"), default="synthetic")
    parser.add_argument("--split", default="all", help="train|final|mid|all")
    parser.add_argument("--out", default=None)
    parser.add_argument("--concurrency", type=int, default=1)
    parser.add_argument("--derive-verifiers", action="store_true")
    args = parser.parse_args(argv)

    if args.split == "all":
        rows = load_split("train") + load_split("final")
    else:
        rows = load_split(args.split)

    out = Path(args.out) if args.out else recorded_path("extras.jsonl")
    if args.mode == "synthetic":
        extras = build_synthetic_extras(rows)
        write_extras(extras, out)
        print(f"wrote {len(extras)} synthetic extras -> {out}")
    else:
        path = asyncio.run(
            record_live_extras(rows, path=out, concurrency=args.concurrency)
        )
        if args.derive_verifiers:
            n = merge_verifiers_from_scores(rows, extras_path=path)
            print(f"derived verifiers appended: {n}")
        print(f"appended live extras -> {path}")


if __name__ == "__main__":
    main()
