"""E8 — oracle labels, retrain difficulty classifier, tune thresholds (train only).

Never reads locked-test query_ids (guarded).
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent
REPO = ROOT.parent
BACKEND = REPO / "backend"
for p in (str(REPO), str(BACKEND)):
    if p not in sys.path:
        sys.path.insert(0, p)

from eval.guard import assert_not_locked  # noqa: E402
from eval.schema import EvalRow  # noqa: E402
from eval.split import load_rows  # noqa: E402

VERSION = "e8_v1"
ARTIFACTS = BACKEND / "artifacts"
CONFIG = BACKEND / "config"
OUT_DIR = ROOT / "e8"
ORACLE_PATH = OUT_DIR / f"oracle_train_{VERSION}.jsonl"
REPORT_PATH = OUT_DIR / f"report_{VERSION}.json"
FROZEN_PATH = ARTIFACTS / f"router_settings_{VERSION}.json"
MODEL_PATH = ARTIFACTS / f"difficulty_clf_{VERSION}.joblib"


@dataclass
class TrainExample:
    query_id: str
    text: str
    group: str
    oracle_tier: str  # small|medium|large|none
    hard: int  # 1 if small fails / needs escalate
    source: str  # old|new


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def _index_records(records: list[dict[str, Any]]) -> dict[tuple[str, str], dict[str, Any]]:
    return {(r["query_id"], r["tier"]): r for r in records}


def _passes(rec: dict[str, Any] | None) -> bool:
    return bool(rec and not rec.get("error") and float(rec.get("score") or 0.0) >= 1.0)


def oracle_tier_for(qid: str, idx: dict[tuple[str, str], dict[str, Any]]) -> str:
    if _passes(idx.get((qid, "small"))):
        return "small"
    if _passes(idx.get((qid, "medium"))):
        return "medium"
    if _passes(idx.get((qid, "large"))):
        return "large"
    return "none"


def build_new_train_examples() -> list[TrainExample]:
    split = json.loads((ROOT / "split.json").read_text(encoding="utf-8"))
    train_ids = list(split["train_ids"])
    assert_not_locked(train_ids, context="e8.new_train")
    rows = {r.query_id: r for r in load_rows()}
    idx = _index_records(_load_jsonl(BACKEND / "bench" / "recorded" / "eval_tiers.jsonl"))
    out: list[TrainExample] = []
    for qid in train_ids:
        row = rows[qid]
        text = "\n".join(m["content"] for m in row.messages)
        ot = oracle_tier_for(qid, idx)
        out.append(
            TrainExample(
                query_id=qid,
                text=text,
                group=row.group,
                oracle_tier=ot,
                hard=0 if ot == "small" else 1,
                source="new",
            )
        )
    return out


def build_old_train_examples() -> list[TrainExample]:
    from bench.dataset import load_split

    rows = load_split("train")
    idx = _index_records(_load_jsonl(BACKEND / "bench" / "recorded" / "tiers.jsonl"))
    ids = [r.id for r in rows]
    assert_not_locked(ids, context="e8.old_train")
    out: list[TrainExample] = []
    for row in rows:
        ot = oracle_tier_for(row.id, idx)
        out.append(
            TrainExample(
                query_id=row.id,
                text=row.text,
                group=row.group,
                oracle_tier=ot,
                hard=0 if ot == "small" else 1,
                source="old",
            )
        )
    return out


def write_oracle(examples: list[TrainExample]) -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    with ORACLE_PATH.open("w", encoding="utf-8") as f:
        for ex in examples:
            f.write(
                json.dumps(
                    {
                        "query_id": ex.query_id,
                        "group": ex.group,
                        "oracle_tier": ex.oracle_tier,
                        "hard": ex.hard,
                        "source": ex.source,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )


def train_classifier(examples: list[TrainExample]):
    from app.estimator.classifier import train_difficulty_classifier

    ids = [e.query_id for e in examples]
    assert_not_locked(ids, context="e8.train_classifier")
    texts = [e.text for e in examples]
    labels = [e.hard for e in examples]
    model, report = train_difficulty_classifier(
        texts, labels, model_path=MODEL_PATH, random_state=20261201
    )
    # Also refresh the default artifact the router loads.
    default_path = ARTIFACTS / "difficulty_clf.joblib"
    import shutil

    shutil.copy2(MODEL_PATH, default_path)
    return model, report


def _predicted_route(difficulty: float, medium: float, hard: float, u_lo: float, u_hi: float) -> int:
    uncertain = u_lo <= difficulty <= u_hi
    if difficulty >= hard:
        base = 3
    elif difficulty >= medium:
        base = 2
    else:
        base = 1
    if uncertain:
        return min(3, base + 1)
    return base


def tune_policy_thresholds(examples: list[TrainExample], model) -> dict[str, Any]:
    """Grid-search thresholds on train only; optimize large-needed recall then cost proxy."""
    assert_not_locked([e.query_id for e in examples], context="e8.tune_policy")
    probs = []
    for ex in examples:
        p, _ = model.predict_proba(ex.text)
        probs.append((ex, p))

    medium_grid = [0.15, 0.20, 0.25, 0.30, 0.35]
    hard_grid = [0.55, 0.60, 0.65, 0.70, 0.75, 0.80]
    band_grid = [(0.35, 0.55), (0.40, 0.60), (0.45, 0.65), (0.30, 0.50)]

    large_needed = [ex for ex, _ in probs if ex.oracle_tier in {"large", "none"}]
    n_large = max(len(large_needed), 1)

    best = None
    grid_rows = []
    for medium in medium_grid:
        for hard in hard_grid:
            if hard <= medium + 0.15:
                continue
            for u_lo, u_hi in band_grid:
                if not (u_lo < u_hi):
                    continue
                # Keep uncertain band overlapping mid range.
                tp = 0
                for ex, p in probs:
                    route = _predicted_route(p, medium, hard, u_lo, u_hi)
                    if ex.oracle_tier in {"large", "none"} and route == 3:
                        tp += 1
                recall = tp / n_large
                # Cost proxy: mean predicted route
                mean_route = sum(
                    _predicted_route(p, medium, hard, u_lo, u_hi) for _, p in probs
                ) / max(len(probs), 1)
                # Prefer high recall on large-needed; break ties with lower mean route.
                score = recall * 100.0 - mean_route
                item = {
                    "medium": medium,
                    "hard": hard,
                    "uncertain_low": u_lo,
                    "uncertain_high": u_hi,
                    "large_needed_recall": recall,
                    "mean_route": mean_route,
                    "score": score,
                }
                grid_rows.append(item)
                if best is None or item["score"] > best["score"]:
                    best = item

    always_small_recall = 0.0
    assert best is not None
    assert best["large_needed_recall"] > always_small_recall
    return {"best": best, "grid_top": sorted(grid_rows, key=lambda x: -x["score"])[:10]}


def tune_confidence_threshold(examples: list[TrainExample]) -> dict[str, Any]:
    """Lightweight confidence tune on NEW train rows only (have extras)."""
    import asyncio

    from app.confidence.bank import RecordedBank
    from app.confidence.combine import ConfidenceConfig, get_confidence_config
    from bench.replay import replay_rows
    from bench.schema import QueryRow

    new_ex = [e for e in examples if e.source == "new"]
    assert_not_locked([e.query_id for e in new_ex], context="e8.tune_confidence")
    rows_by_id = {r.query_id: r for r in load_rows()}
    # Adapt EvalRow -> QueryRow for replay helpers
    qrows: list[QueryRow] = []
    for ex in new_ex:
        er = rows_by_id[ex.query_id]
        qrows.append(
            QueryRow(
                id=er.query_id,
                text=ex.text,
                group="mid",  # unused for pass mark path in replay scoring via bank
                gold_answer=str(er.gold) if not isinstance(er.gold, dict) else None,
                risk_label=0,
                scoring="exact",
            )
        )

    bank = RecordedBank.load(
        BACKEND / "bench" / "recorded" / "eval_tiers.jsonl",
        BACKEND / "bench" / "recorded" / "eval_extras.jsonl",
    )
    base = get_confidence_config()
    grid = [0.35, 0.45, 0.55, 0.65, 0.75]
    best = None
    results = []

    async def run() -> dict[str, Any]:
        nonlocal best
        for thr in grid:
            cfg = ConfidenceConfig(
                threshold=thr,
                agreement_weight=base.agreement_weight,
                verifier_weight=base.verifier_weight,
                similarity_threshold=base.similarity_threshold,
                max_escalations=base.max_escalations,
                verifier_retries=base.verifier_retries,
            )
            replayed = await replay_rows(
                qrows,
                bank=bank,
                threshold=thr,
                config=cfg,
                strategy_name=f"e8_thr_{thr}",
            )
            acc = replayed.summary.accuracy
            cost = replayed.summary.mean_cost
            score = acc - 40.0 * cost
            item = {
                "threshold": thr,
                "accuracy": acc,
                "mean_cost": cost,
                "score": score,
            }
            results.append(item)
            if best is None or score > best["score"]:
                best = item
        return {"best": best, "grid": results}

    return asyncio.run(run())


def freeze_settings(
    *,
    policy_best: dict[str, Any],
    confidence_best: dict[str, Any],
    train_report: dict[str, Any],
) -> Path:
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    frozen = {
        "version": VERSION,
        "model_path": str(MODEL_PATH.relative_to(BACKEND)),
        "policy_thresholds": {
            "medium": policy_best["medium"],
            "hard": policy_best["hard"],
            "uncertain_low": policy_best["uncertain_low"],
            "uncertain_high": policy_best["uncertain_high"],
            "budget_scale": 0.50,
        },
        "confidence_threshold": confidence_best["threshold"],
        "train_report": train_report,
        "notes": "Frozen in E8 on train rows only; locked test not used.",
    }
    FROZEN_PATH.write_text(json.dumps(frozen, indent=2) + "\n", encoding="utf-8")

    # Write live config files the router already loads.
    policy_path = CONFIG / "policy.yaml"
    raw = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    raw["thresholds"] = {
        "medium": float(policy_best["medium"]),
        "hard": float(policy_best["hard"]),
        "uncertain_low": float(policy_best["uncertain_low"]),
        "uncertain_high": float(policy_best["uncertain_high"]),
        "budget_scale": 0.50,
    }
    # Keep a versioned copy; overwrite active policy thresholds.
    (CONFIG / f"policy_{VERSION}.yaml").write_text(
        yaml.safe_dump(raw, sort_keys=False), encoding="utf-8"
    )
    policy_path.write_text(yaml.safe_dump(raw, sort_keys=False), encoding="utf-8")

    conf_path = CONFIG / "confidence.yaml"
    conf = yaml.safe_load(conf_path.read_text(encoding="utf-8")) or {}
    conf["threshold"] = float(confidence_best["threshold"])
    (CONFIG / f"confidence_{VERSION}.yaml").write_text(
        yaml.safe_dump(conf, sort_keys=False), encoding="utf-8"
    )
    conf_path.write_text(yaml.safe_dump(conf, sort_keys=False), encoding="utf-8")

    # Symlink/copy settings for loader convenience
    (ARTIFACTS / "router_settings_current.json").write_text(
        json.dumps(frozen, indent=2) + "\n", encoding="utf-8"
    )
    return FROZEN_PATH


def evaluate_large_recall(examples: list[TrainExample], model, thr: dict[str, Any]) -> dict[str, float]:
    large_needed = [e for e in examples if e.oracle_tier in {"large", "none"}]
    if not large_needed:
        return {"recall": 1.0, "n_large_needed": 0}
    hit = 0
    for ex in large_needed:
        p, _ = model.predict_proba(ex.text)
        route = _predicted_route(
            p,
            thr["medium"],
            thr["hard"],
            thr["uncertain_low"],
            thr["uncertain_high"],
        )
        if route == 3:
            hit += 1
    return {
        "recall": hit / len(large_needed),
        "n_large_needed": len(large_needed),
        "hits": hit,
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    new_ex = build_new_train_examples()
    old_ex = build_old_train_examples()
    examples = old_ex + new_ex
    write_oracle(examples)

    print("oracle dist", Counter(e.oracle_tier for e in examples))
    print("hard labels", Counter(e.hard for e in examples))
    print("sources", Counter(e.source for e in examples))

    model, report = train_classifier(examples)
    print("trained", report)

    # Ensure router estimator picks up the freshly saved weights.
    import app.estimator.estimator as est

    est._model = None
    est.load_estimator(MODEL_PATH)

    policy_tune = tune_policy_thresholds(examples, model)
    print("policy best", policy_tune["best"])

    conf_tune = tune_confidence_threshold(examples)
    print("confidence best", conf_tune["best"])

    recall = evaluate_large_recall(examples, model, policy_tune["best"])
    print("large-needed recall", recall)
    if recall["n_large_needed"] and recall["recall"] <= 0.0:
        raise SystemExit("TE8.1 failed: recall not above always-small (0)")

    frozen = freeze_settings(
        policy_best=policy_tune["best"],
        confidence_best=conf_tune["best"],
        train_report={
            "n": report.n,
            "n_hard": report.n_hard,
            "holdout_acc": report.holdout_acc,
            "majority_acc": report.majority_acc,
            "model_path": report.path,
            "large_needed_recall": recall,
            "oracle_path": str(ORACLE_PATH),
        },
    )

    payload = {
        "version": VERSION,
        "oracle_path": str(ORACLE_PATH),
        "frozen_settings": str(frozen),
        "policy_tune": policy_tune,
        "confidence_tune": conf_tune,
        "large_needed_recall": recall,
        "classifier": {
            "n": report.n,
            "n_hard": report.n_hard,
            "holdout_acc": report.holdout_acc,
            "majority_acc": report.majority_acc,
            "path": report.path,
        },
    }
    REPORT_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    print("wrote", REPORT_PATH)
    print("froze", frozen)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
