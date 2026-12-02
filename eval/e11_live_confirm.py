"""E11 — live confirmation on ~100 locked-test queries (frozen e8_v1).

Compares live NeuroRoute (real APIs) vs replay on the same subset.

Usage (from repo root):
  source backend/.venv/Scripts/activate
  PYTHONPATH=.:backend python -m eval.e11_live_confirm
  PYTHONPATH=.:backend python -m eval.e11_live_confirm --resume
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
BACKEND = REPO / "backend"
for p in (str(REPO), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

from dotenv import load_dotenv

load_dotenv(REPO / ".env")
load_dotenv(BACKEND / ".env")

import litellm  # noqa: E402

litellm.drop_params = True

from app.confidence.bank import RecordedBank  # noqa: E402
from app.confidence.combine import ConfidenceConfig  # noqa: E402
from app.confidence.loop import run_with_confidence  # noqa: E402
from app.confidence.provider import LiveAnswerProvider, SampledAnswer  # noqa: E402
from app.models.wrapper import call_model  # noqa: E402
from app.planner.routes import ROUTE_MEDIUM, ROUTE_SMALL  # noqa: E402
from bench.replay import _decision_from_estimator, replay_rows, run_to_trial  # noqa: E402
from bench.runner import TrialResult, summarize  # noqa: E402
from eval.e9_locked_replay import (  # noqa: E402
    VERSION,
    apply_frozen,
    eval_to_query_rows,
    load_frozen,
)
from eval.record import BRIEF_SYSTEM  # noqa: E402
from eval.schema import EvalRow  # noqa: E402
from eval.scoring import score  # noqa: E402
from eval.split import load_rows  # noqa: E402

SAMPLE_N = 100
SAMPLE_SEED = 20261201
BUDGET = 1.0

OUT_DIR = BACKEND / "bench" / "results"
SAMPLE_PATH = ROOT / "e11_sample_ids.json"
LIVE_JSONL = OUT_DIR / "e11_live_runs.jsonl"
OUT_JSON = OUT_DIR / "e11_live_confirm.json"
OUT_REPORT = ROOT / "E11_REPORT.md"
LOG_PATH = BACKEND / "bench" / "recorded" / "logs" / "e11_live.log"

TIERS_PATH = BACKEND / "bench" / "recorded" / "eval_tiers.jsonl"
EXTRAS_PATH = BACKEND / "bench" / "recorded" / "eval_extras.jsonl"

ACC_TOL = 0.03  # ~3 percentage points
COST_TOL = 0.10  # ~10% relative


def _log(msg: str) -> None:
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with LOG_PATH.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def _load_locked() -> list[EvalRow]:
    split = json.loads((ROOT / "split.json").read_text(encoding="utf-8"))
    locked = set(split["locked_test_ids"])
    return [r for r in load_rows() if r.query_id in locked]


def pick_sample(rows: list[EvalRow], n: int = SAMPLE_N, seed: int = SAMPLE_SEED) -> list[EvalRow]:
    """Stratified sample across groups; deterministic seed."""
    by_g: dict[str, list[EvalRow]] = defaultdict(list)
    for r in rows:
        by_g[r.group].append(r)
    for g in by_g:
        by_g[g].sort(key=lambda r: r.query_id)

    groups = sorted(by_g.keys())
    total = len(rows)
    # Proportional quotas, then fill remainder by largest groups.
    quotas: dict[str, int] = {}
    allocated = 0
    for g in groups:
        q = int(round(len(by_g[g]) * n / total))
        q = min(q, len(by_g[g]))
        quotas[g] = q
        allocated += q
    while allocated < n:
        g = max(groups, key=lambda x: len(by_g[x]) - quotas[x])
        if quotas[g] >= len(by_g[g]):
            break
        quotas[g] += 1
        allocated += 1
    while allocated > n:
        g = max(groups, key=lambda x: quotas[x])
        if quotas[g] <= 0:
            break
        quotas[g] -= 1
        allocated -= 1

    rng = random.Random(seed)
    picked: list[EvalRow] = []
    for g in groups:
        pool = list(by_g[g])
        rng.shuffle(pool)
        picked.extend(pool[: quotas[g]])
    picked.sort(key=lambda r: r.query_id)
    return picked


def _call_opts(row: EvalRow) -> dict[str, Any]:
    if row.group in {"code", "maths"}:
        return {"max_tokens": 768}
    if row.group == "multiturn":
        return {"max_tokens": 256}
    return {}


def _messages_for(row: EvalRow, *, rag_block: str | None = None) -> list[dict[str, str]]:
    msgs = [{"role": "system", "content": BRIEF_SYSTEM}]
    history = list(row.messages)
    if rag_block and history:
        last = dict(history[-1])
        last["content"] = f"Context:\n{rag_block}\n\nQuestion: {last['content']}"
        history = history[:-1] + [last]
    msgs.extend(history)
    return msgs


class EvalLiveAnswerProvider(LiveAnswerProvider):
    """Live provider that uses EvalRow chat history (matches E6 recording)."""

    def __init__(self, rows_by_id: dict[str, EvalRow], **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.rows_by_id = rows_by_id

    async def sample(
        self,
        prompt: str,
        *,
        route: int,
        sample_index: int = 0,
        query_id: str | None = None,
    ) -> SampledAnswer:
        if not query_id or query_id not in self.rows_by_id:
            return await super().sample(
                prompt, route=route, sample_index=sample_index, query_id=query_id
            )
        row = self.rows_by_id[query_id]
        tier = "small" if route <= ROUTE_SMALL else ("medium" if route == ROUTE_MEDIUM else "large")
        rag_block = None
        if route == ROUTE_MEDIUM:
            try:
                from app.rag.retrieve import retrieve

                hit = await asyncio.wait_for(
                    retrieve(row.question_text(), top_k=3),
                    timeout=5.0,
                )
                rag_block = "\n".join(f"- {p.text}" for p in hit.passages)
            except Exception:
                rag_block = ""

        temp = 0.0 if sample_index == 0 else (0.7 if sample_index == 1 else 0.9)
        try:
            result = await call_model(
                tier,
                _messages_for(row, rag_block=rag_block),
                temperature=temp,
                use_cache=sample_index == 0,
                **_call_opts(row),
            )
            return SampledAnswer(
                text=str(result.text or ""),
                cost_usd=float(result.cost_usd or 0.0),
                latency_ms=float(result.latency_ms or 0.0),
                tokens_in=int(result.tokens_in or 0),
                tokens_out=int(result.tokens_out or 0),
                model_name=str(result.model_name or ""),
                tier=tier,
                error=result.error,
            )
        except Exception as exc:
            return SampledAnswer(
                text="",
                cost_usd=0.0,
                latency_ms=0.0,
                tier=tier,
                error=f"{type(exc).__name__}: {exc}",
            )


def _load_done_live(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    out: dict[str, dict[str, Any]] = {}
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            out[str(rec["query_id"])] = rec
    return out


def _append_live(path: Path, rec: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")
        f.flush()


async def run_live(
    eval_rows: list[EvalRow],
    conf: ConfidenceConfig,
    *,
    resume: bool = True,
) -> list[dict[str, Any]]:
    rows_by_id = {r.query_id: r for r in eval_rows}
    qrows = {r.id: r for r in eval_to_query_rows(eval_rows)}
    provider = EvalLiveAnswerProvider(rows_by_id, verifier_retries=conf.verifier_retries)
    done = _load_done_live(LIVE_JSONL) if resume else {}
    remaining = [r for r in eval_rows if r.query_id not in done]
    _log(f"live start remaining={len(remaining)} done={len(done)} n={len(eval_rows)}")

    for i, er in enumerate(remaining, 1):
        qr = qrows[er.query_id]
        t0 = time.perf_counter()
        try:
            decision = _decision_from_estimator(qr, BUDGET)
            run = await run_with_confidence(
                qr.text,
                budget=BUDGET,
                provider=provider,
                config=conf,
                threshold=conf.threshold,
                query_id=er.query_id,
                decision=decision,
            )
            sc = float(score(er, run.answer or ""))
            err = None if (run.answer or "").strip() else "empty_answer"
            rec = {
                "query_id": er.query_id,
                "group": er.group,
                "answer": run.answer,
                "score": sc,
                "initial_route": run.initial_route,
                "final_route": run.final_route,
                "escalations": run.escalations,
                "confidence": run.confidence,
                "agreement": run.agreement,
                "verifier": run.verifier,
                "total_cost_usd": run.total_cost_usd,
                "total_latency_ms": run.total_latency_ms,
                "overhead_ms": (time.perf_counter() - t0) * 1000 - run.total_latency_ms,
                "n_steps": len(run.steps),
                "error": err,
            }
        except Exception as exc:
            rec = {
                "query_id": er.query_id,
                "group": er.group,
                "answer": "",
                "score": 0.0,
                "initial_route": None,
                "final_route": 3,
                "escalations": 0,
                "confidence": 0.0,
                "agreement": 0.0,
                "verifier": 0.0,
                "total_cost_usd": 0.0,
                "total_latency_ms": 0.0,
                "overhead_ms": 0.0,
                "n_steps": 0,
                "error": f"{type(exc).__name__}: {exc}",
            }
        _append_live(LIVE_JSONL, rec)
        done[er.query_id] = rec
        _log(
            f"live {i}/{len(remaining)} {er.query_id} route={rec.get('final_route')} "
            f"score={rec['score']} cost={rec['total_cost_usd']:.6f} err={rec.get('error')}"
        )

    # Preserve sample order
    return [done[r.query_id] for r in eval_rows]


async def run_replay(
    eval_rows: list[EvalRow],
    conf: ConfidenceConfig,
) -> dict[str, Any]:
    qrows = eval_to_query_rows(eval_rows)
    bank = RecordedBank.load(TIERS_PATH, EXTRAS_PATH)
    replayed = await replay_rows(
        qrows,
        bank=bank,
        budget=BUDGET,
        threshold=conf.threshold,
        config=conf,
        strategy_name="neuroroute_replay_e11",
    )
    per: dict[str, dict[str, Any]] = {}
    trials: list[TrialResult] = []
    rows_by_id = {r.id: r for r in qrows}
    eval_by_id = {r.query_id: r for r in eval_rows}
    for run in replayed.runs:
        qid = str(run.query_id)
        trial = run_to_trial(run, rows_by_id[qid], bank)
        # Keep eval group labels (not mapped mid/math/knowledge) for E11 tables.
        trial.group = eval_by_id[qid].group
        trials.append(trial)
        per[qid] = {
            "query_id": qid,
            "group": eval_by_id[qid].group,
            "answer": run.answer,
            "score": trial.score,
            "initial_route": run.initial_route,
            "final_route": run.final_route,
            "escalations": run.escalations,
            "total_cost_usd": run.total_cost_usd,
            "total_latency_ms": run.total_latency_ms,
        }
    summary = summarize("neuroroute_replay_e11", trials, rows_by_id)
    return {"summary": summary.to_dict(), "per_query": per, "runs": [r.to_dict() for r in replayed.runs]}


def summarize_live(live_recs: list[dict[str, Any]], eval_rows: list[EvalRow]) -> dict[str, Any]:
    qrows = {r.id: r for r in eval_to_query_rows(eval_rows)}
    trials = [
        TrialResult(
            query_id=rec["query_id"],
            group=rec["group"],
            tier={1: "small", 2: "medium", 3: "large"}.get(int(rec.get("final_route") or 3), "large"),
            answer=str(rec.get("answer") or ""),
            score=float(rec.get("score") or 0.0),
            tokens_in=0,
            tokens_out=0,
            cost_usd=float(rec.get("total_cost_usd") or 0.0),
            latency_ms=float(rec.get("total_latency_ms") or 0.0),
            model_name="live",
            error=rec.get("error"),
        )
        for rec in live_recs
    ]
    summary = summarize("neuroroute_live_e11", trials, qrows)
    route_c = Counter(int(r.get("final_route") or 3) for r in live_recs)
    n = max(len(live_recs), 1)
    return {
        "summary": summary.to_dict(),
        "route_share": {str(k): v / n for k, v in sorted(route_c.items())},
        "errors": sum(1 for r in live_recs if r.get("error")),
    }


def compare(replay: dict[str, Any], live: dict[str, Any]) -> dict[str, Any]:
    ra = float(replay["summary"]["accuracy"])
    la = float(live["summary"]["accuracy"])
    rc = float(replay["summary"]["mean_cost"])
    lc = float(live["summary"]["mean_cost"])
    acc_gap = la - ra
    cost_rel = (lc - rc) / max(rc, 1e-12)
    te11_1 = abs(acc_gap) <= ACC_TOL
    te11_2 = abs(cost_rel) <= COST_TOL
    return {
        "accuracy": {"replay": ra, "live": la, "gap": acc_gap, "tol": ACC_TOL, "pass": te11_1},
        "mean_cost": {
            "replay": rc,
            "live": lc,
            "rel_gap": cost_rel,
            "tol": COST_TOL,
            "pass": te11_2,
        },
        "pass_te11_1": te11_1,
        "pass_te11_2": te11_2,
        "pass_te11_3_needed": (not te11_1) or (not te11_2),
    }


def write_report(payload: dict[str, Any]) -> None:
    c = payload["compare"]
    sample = payload["sample"]
    lines = [
        "# E11 — Live confirmation",
        "",
        f"Frozen settings: **{payload['frozen_version']}**. Live NeuroRoute vs replay on the same subset.",
        "",
        f"- Sample: **{sample['n']}** locked-test queries (seed `{sample['seed']}`)",
        f"- Groups: `{sample['group_counts']}`",
        f"- Budget: **{BUDGET}**",
        "",
        "## Headline (same queries)",
        "",
        "| Mode | Accuracy | Mean cost | p50 lat (ms) | p95 lat (ms) |",
        "|---|---:|---:|---:|---:|",
    ]
    for key in ("replay", "live"):
        s = payload[key]["summary"]
        lines.append(
            f"| {key} | {s['accuracy']:.3f} | {s['mean_cost']:.6f} | "
            f"{s['p50_latency_ms']:.1f} | {s['p95_latency_ms']:.1f} |"
        )
    lines += [
        "",
        "## Gaps",
        "",
        f"- Accuracy gap (live − replay): **{c['accuracy']['gap']:+.4f}** "
        f"(tol ±{ACC_TOL}) → TE11.1 **{c['pass_te11_1']}**",
        f"- Cost relative gap: **{c['mean_cost']['rel_gap']:+.1%}** "
        f"(tol ±{COST_TOL:.0%}) → TE11.2 **{c['pass_te11_2']}**",
        f"- TE11.3 re-record needed: **{c['pass_te11_3_needed']}**",
        "",
        "### Route share",
        "",
        f"- Replay: `{payload['replay'].get('route_share')}`",
        f"- Live: `{payload['live'].get('route_share')}`",
        "",
        "### Per-group accuracy",
        "",
        "| Group | Replay | Live |",
        "|---|---:|---:|",
    ]
    rg = payload["replay"]["summary"].get("per_group_accuracy") or {}
    lg = payload["live"]["summary"].get("per_group_accuracy") or {}
    for g in sorted(set(rg) | set(lg)):
        lines.append(f"| {g} | {rg.get(g, 0):.3f} | {lg.get(g, 0):.3f} |")
    if payload.get("notes"):
        lines += ["", "## Notes", ""]
        for n in payload["notes"]:
            lines.append(f"- {n}")
    lines += [
        "",
        f"- Full JSON: `{OUT_JSON}`",
        f"- Live runs: `{LIVE_JSONL}`",
        f"- Sample ids: `{SAMPLE_PATH}`",
        "",
    ]
    OUT_REPORT.write_text("\n".join(lines) + "\n", encoding="utf-8")


async def amain(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="E11 live confirmation")
    parser.add_argument("--n", type=int, default=SAMPLE_N)
    parser.add_argument("--seed", type=int, default=SAMPLE_SEED)
    parser.add_argument("--resume", action="store_true", default=True)
    parser.add_argument("--fresh", action="store_true", help="Ignore prior live jsonl")
    parser.add_argument("--replay-only", action="store_true")
    args = parser.parse_args(argv)

    frozen = load_frozen()
    conf = apply_frozen(frozen)
    _log(f"applied frozen {frozen['version']} thr={conf.threshold}")

    locked = _load_locked()
    if SAMPLE_PATH.exists() and not args.fresh:
        meta = json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))
        id_set = set(meta["query_ids"])
        sample = [r for r in locked if r.query_id in id_set]
        sample.sort(key=lambda r: r.query_id)
        _log(f"loaded sample ids n={len(sample)} from {SAMPLE_PATH}")
    else:
        sample = pick_sample(locked, n=args.n, seed=args.seed)
        meta = {
            "n": len(sample),
            "seed": args.seed,
            "query_ids": [r.query_id for r in sample],
            "group_counts": dict(Counter(r.group for r in sample)),
        }
        SAMPLE_PATH.write_text(json.dumps(meta, indent=2) + "\n", encoding="utf-8")
        _log(f"wrote sample n={meta['n']} groups={meta['group_counts']}")

    if args.fresh and LIVE_JSONL.exists():
        LIVE_JSONL.unlink()
        _log("cleared prior live jsonl")

    _log("running replay on sample…")
    replay = await run_replay(sample, conf)
    route_c = Counter(int(v["final_route"]) for v in replay["per_query"].values())
    n = max(len(sample), 1)
    replay["route_share"] = {str(k): v / n for k, v in sorted(route_c.items())}
    _log(
        f"replay acc={replay['summary']['accuracy']:.3f} "
        f"cost={replay['summary']['mean_cost']:.6f}"
    )

    if args.replay_only:
        live_block = {"summary": {}, "route_share": {}, "errors": 0, "skipped": True}
        cmp = {}
        payload = {
            "frozen_version": VERSION,
            "sample": meta,
            "replay": replay,
            "live": live_block,
            "compare": cmp,
            "notes": ["replay-only mode; live not run"],
        }
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return 0

    live_recs = await run_live(sample, conf, resume=not args.fresh)
    live = summarize_live(live_recs, sample)
    cmp = compare(replay, live)

    notes = [
        "Live uses real APIs (tier models + verifier); replay uses recorded bank.",
        "Accuracy scored with eval.scoring on live answers; replay uses recorded tier scores.",
    ]
    if cmp["pass_te11_3_needed"]:
        notes.append(
            "Gap outside TE11.1/TE11.2 tolerance — report both runs; "
            "re-record only if model IDs / providers changed."
        )

    payload = {
        "frozen_version": VERSION,
        "budget": BUDGET,
        "sample": meta,
        "replay": {
            "summary": replay["summary"],
            "route_share": replay["route_share"],
            "per_query": replay["per_query"],
        },
        "live": {
            "summary": live["summary"],
            "route_share": live["route_share"],
            "errors": live["errors"],
            "per_query": {r["query_id"]: r for r in live_recs},
        },
        "compare": cmp,
        "notes": notes,
        "disclaimer": "live confirmation on locked-test subset",
    }
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    # Slim JSON for dashboard (drop bulky per_query from main file? keep it — E12 needs it)
    OUT_JSON.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    write_report(payload)
    _log(f"wrote {OUT_JSON}")
    _log(f"wrote {OUT_REPORT}")
    _log(
        f"TE11.1={cmp['pass_te11_1']} TE11.2={cmp['pass_te11_2']} "
        f"acc_gap={cmp['accuracy']['gap']:+.4f} cost_rel={cmp['mean_cost']['rel_gap']:+.1%}"
    )
    return 0


def main() -> int:
    return asyncio.run(amain())


if __name__ == "__main__":
    raise SystemExit(main())
