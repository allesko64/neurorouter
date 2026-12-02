from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.estimator.classifier import train_difficulty_classifier
from bench.dataset import load_split
from bench.pass_marks import passed
from bench.record import index_recorded, load_recorded, recorded_path


def _assert_no_locked_test_ids(ids: list[str]) -> None:
    """E5.4 — fail loudly if training touches a locked-test query_id."""
    repo_root = Path(__file__).resolve().parents[3]
    if str(repo_root) not in sys.path:
        sys.path.insert(0, str(repo_root))
    try:
        from eval.guard import assert_not_locked
    except ImportError:
        return
    assert_not_locked(ids, context="estimator.train")


def labels_from_recordings(
    split: str = "train",
    recorded: str | None = None,
) -> tuple[list[str], list[int], list[str]]:
    rows = load_split(split)
    idx = index_recorded(load_recorded(recorded or recorded_path()))
    texts: list[str] = []
    labels: list[int] = []
    ids: list[str] = []
    for row in rows:
        rec = idx.get((row.id, "small"))
        if rec is None:
            raise KeyError(f"missing small recording for {row.id}")
        hard = 0 if passed(float(rec["score"]), row) else 1
        texts.append(row.text)
        labels.append(hard)
        ids.append(row.id)
    _assert_no_locked_test_ids(ids)
    return texts, labels, ids


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="estimator.train")
    p.add_argument("--split", default="train")
    p.add_argument("--out", default=None)
    args = p.parse_args(argv)

    texts, labels, _ids = labels_from_recordings(split=args.split)
    model, report = train_difficulty_classifier(texts, labels, model_path=args.out)
    _ = model
    print(json.dumps(report.__dict__, indent=2))
    if report.holdout_acc + 1e-9 < report.majority_acc:
        print(
            "warning: holdout_acc <= majority_acc "
            f"({report.holdout_acc:.3f} vs {report.majority_acc:.3f})",
            file=sys.stderr,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
