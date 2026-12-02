"""E6 — record small/medium/large (+ extras) for every new eval row.

Resumable + cached. Failed calls are stored as explicit error rows.

Usage (from repo root):
  PYTHONPATH=.:backend python -m eval.record --tiers
  PYTHONPATH=.:backend python -m eval.record --extras
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from pathlib import Path
from typing import Any, Iterable, Sequence

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
BACKEND = REPO / "backend"
for p in (str(REPO), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

from dotenv import load_dotenv

load_dotenv(REPO / ".env")
load_dotenv(BACKEND / ".env")

# Backup Groq models (e.g. allam-2-7b) reject reasoning_effort; drop unsupported params.
import litellm  # noqa: E402

litellm.drop_params = True

from app.models.wrapper import call_model  # noqa: E402
from eval.schema import EvalRow  # noqa: E402
from eval.scoring import score  # noqa: E402
from eval.split import load_rows  # noqa: E402

RECORDED_DIR = BACKEND / "bench" / "recorded"
TIERS_OUT = RECORDED_DIR / "eval_tiers.jsonl"
EXTRAS_OUT = RECORDED_DIR / "eval_extras.jsonl"
LOG_DIR = RECORDED_DIR / "logs"

BRIEF_SYSTEM = (
    "Answer briefly and directly. Do not narrate your reasoning. "
    "If a final numeric or letter answer is required, put it clearly at the end."
)

DEFAULT_TIERS = ("small", "medium", "large")
EXTRA_TIERS = ("small_2", "small_3", "medium_rag")


def _log(path: Path, msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_recorded(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def existing_pairs(path: Path) -> set[tuple[str, str]]:
    return {(r["query_id"], r["tier"]) for r in load_recorded(path)}


def _append(path: Path, rec: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()


def _messages_for(row: EvalRow, *, rag_block: str | None = None) -> list[dict[str, str]]:
    msgs = [{"role": "system", "content": BRIEF_SYSTEM}]
    history = list(row.messages)
    if rag_block and history:
        last = dict(history[-1])
        last["content"] = f"Context:\n{rag_block}\n\nQuestion: {last['content']}"
        history = history[:-1] + [last]
    msgs.extend(history)
    return msgs


def _call_opts(row: EvalRow) -> dict[str, Any]:
    # Keep low reasoning; allow a bit more room for code / maths.
    if row.group in {"code", "maths"}:
        return {"max_tokens": 768}
    if row.group == "multiturn":
        return {"max_tokens": 256}
    return {}


async def _call_once_scored(
    row: EvalRow,
    tier: str,
    *,
    temperature: float,
    use_cache: bool,
    rag: bool = False,
    force_backup: bool = False,
) -> dict[str, Any]:
    rag_block = None
    if rag:
        try:
            from app.rag.retrieve import retrieve

            hit = await asyncio.wait_for(
                retrieve(row.question_text(), top_k=3),
                timeout=5.0,
            )
            rag_block = "\n".join(f"- {p.text}" for p in hit.passages)
        except Exception:
            rag_block = ""

    model_tier = "small" if tier in {"small_2", "small_3"} else ("medium" if tier == "medium_rag" else tier)
    try:
        result = await call_model(
            model_tier,
            _messages_for(row, rag_block=rag_block),
            temperature=temperature,
            use_cache=use_cache,
            force_backup=force_backup,
            **_call_opts(row),
        )
        answer = result.text or ""
        err = result.error
        sc = 0 if err else score(row, answer)
        return {
            "query_id": row.query_id,
            "tier": tier,
            "answer": answer,
            "score": float(sc),
            "tokens_in": int(result.tokens_in or 0),
            "tokens_out": int(result.tokens_out or 0),
            "cost_usd": float(result.cost_usd or 0.0),
            "latency_ms": float(result.latency_ms or 0.0),
            "model_name": result.model_name or "",
            "error": err,
            "group": row.group,
        }
    except Exception as exc:
        return {
            "query_id": row.query_id,
            "tier": tier,
            "answer": "",
            "score": 0.0,
            "tokens_in": 0,
            "tokens_out": 0,
            "cost_usd": 0.0,
            "latency_ms": 0.0,
            "model_name": "",
            "error": f"{type(exc).__name__}: {exc}",
            "group": row.group,
        }


async def record_jobs(
    rows: Sequence[EvalRow],
    tiers: Iterable[str],
    *,
    out: Path,
    log_path: Path,
    concurrency: int = 1,
    use_cache: bool = True,
) -> Path:
    done = existing_pairs(out)
    tier_list = list(tiers)
    jobs: list[tuple[EvalRow, str]] = []
    for row in rows:
        for tier in tier_list:
            if (row.query_id, tier) not in done:
                jobs.append((row, tier))

    _log(log_path, f"start remaining={len(jobs)} done={len(done)} -> {out}")
    if not jobs:
        _log(log_path, "nothing to do")
        return out

    sem = asyncio.Semaphore(max(1, concurrency))
    completed = 0
    errors = 0

    async def one(row: EvalRow, tier: str) -> None:
        nonlocal completed, errors
        async with sem:
            temp = 0.0
            rag = False
            cache = use_cache
            force_backup = False
            if tier == "small_2":
                temp = 0.7
                cache = False
            elif tier == "small_3":
                temp = 0.9
                cache = False
            elif tier == "medium_rag":
                rag = True

            rec = await _call_once_scored(
                row,
                tier,
                temperature=temp,
                use_cache=cache,
                rag=rag,
                force_backup=force_backup,
            )
            # One retry on hard failure (E6.6)
            if rec.get("error"):
                await asyncio.sleep(1.0)
                rec = await _call_once_scored(
                    row,
                    tier,
                    temperature=temp,
                    use_cache=False,
                    rag=rag,
                    force_backup=force_backup,
                )
            if rec.get("error"):
                errors += 1
            _append(out, rec)
            completed += 1
            if completed % 10 == 0 or completed == len(jobs):
                _log(
                    log_path,
                    f"progress {completed}/{len(jobs)} errors={errors} "
                    f"last={rec['query_id']}:{rec['tier']} score={rec['score']} err={rec.get('error')}",
                )

    await asyncio.gather(*(one(r, t) for r, t in jobs))
    _log(log_path, f"done completed={completed} errors={errors}")
    return out


async def amain(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="eval.record")
    p.add_argument("--tiers", action="store_true", help="Record small/medium/large")
    p.add_argument("--extras", action="store_true", help="Record small_2/small_3/medium_rag")
    p.add_argument("--all", action="store_true", help="Tiers then extras")
    p.add_argument("--concurrency", type=int, default=1)
    p.add_argument("--limit", type=int, default=0, help="Optional row cap for smoke runs")
    p.add_argument("--no-cache", action="store_true")
    args = p.parse_args(argv)

    if not (args.tiers or args.extras or args.all):
        args.tiers = True

    rows = load_rows()
    if args.limit and args.limit > 0:
        rows = rows[: args.limit]

    LOG_DIR.mkdir(parents=True, exist_ok=True)
    use_cache = not args.no_cache

    if args.tiers or args.all:
        await record_jobs(
            rows,
            DEFAULT_TIERS,
            out=TIERS_OUT,
            log_path=LOG_DIR / "eval_tiers.log",
            concurrency=args.concurrency,
            use_cache=use_cache,
        )
    if args.extras or args.all:
        await record_jobs(
            rows,
            EXTRA_TIERS,
            out=EXTRAS_OUT,
            log_path=LOG_DIR / "eval_extras.log",
            concurrency=args.concurrency,
            use_cache=use_cache,
        )
    return 0


def main(argv: list[str] | None = None) -> int:
    return asyncio.run(amain(argv))


if __name__ == "__main__":
    raise SystemExit(main())
