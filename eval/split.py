"""E5 — split new rows ~40% train / 60% locked test; write guard helpers."""

from __future__ import annotations

import json
import random
import stat
from collections import Counter, defaultdict
from pathlib import Path

from eval.build_rows import read_seed
from eval.schema import EvalRow

ROOT = Path(__file__).resolve().parent
ROWS = ROOT / "rows.jsonl"
SPLIT = ROOT / "split.json"
LOCKED = ROOT / "locked_test.jsonl"
TRAIN = ROOT / "train.jsonl"
DEV_NOTE = ROOT / "OLD_SPLITS.md"


def load_rows(path: Path = ROWS) -> list[EvalRow]:
    rows: list[EvalRow] = []
    with path.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(EvalRow.from_dict(json.loads(line)))
    return rows


def stratified_split(
    rows: list[EvalRow],
    *,
    train_frac: float = 0.4,
    seed: int | None = None,
) -> dict[str, list[str]]:
    seed = read_seed() if seed is None else seed
    rng = random.Random(seed + 99)
    by_group: dict[str, list[EvalRow]] = defaultdict(list)
    for r in rows:
        by_group[r.group].append(r)

    train_ids: list[str] = []
    test_ids: list[str] = []
    for group, items in sorted(by_group.items()):
        items = list(items)
        rng.shuffle(items)
        n_train = max(1, int(round(len(items) * train_frac)))
        # Keep at least one in test when group has 2+.
        if len(items) >= 2:
            n_train = min(n_train, len(items) - 1)
        train_part = items[:n_train]
        test_part = items[n_train:]
        train_ids.extend(r.query_id for r in train_part)
        test_ids.extend(r.query_id for r in test_part)

    return {
        "seed": seed,
        "train_frac": train_frac,
        "train_ids": sorted(train_ids),
        "locked_test_ids": sorted(test_ids),
    }


def write_split(split: dict, rows: list[EvalRow]) -> None:
    SPLIT.write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    train_set = set(split["train_ids"])
    test_set = set(split["locked_test_ids"])
    by_id = {r.query_id: r for r in rows}

    with TRAIN.open("w", encoding="utf-8") as f:
        for qid in split["train_ids"]:
            f.write(json.dumps(by_id[qid].to_dict(), ensure_ascii=False) + "\n")

    # Locked test: write then mark read-only when the OS allows.
    if LOCKED.exists():
        try:
            LOCKED.chmod(stat.S_IWRITE | stat.S_IREAD)
        except OSError:
            pass
    with LOCKED.open("w", encoding="utf-8") as f:
        for qid in split["locked_test_ids"]:
            f.write(json.dumps(by_id[qid].to_dict(), ensure_ascii=False) + "\n")
    try:
        LOCKED.chmod(stat.S_IREAD)
    except OSError:
        pass

    DEV_NOTE.write_text(
        "\n".join(
            [
                "# Old project rows vs new eval split",
                "",
                "- Old `backend/bench/datasets/train.jsonl` (~70): stays **train**.",
                "- Old `backend/bench/datasets/final.jsonl` (~280): labelled **development set** "
                "(not the headline locked test).",
                "- Old risk slice (`risk_floor.jsonl`): kept aside for the risk-floor test.",
                "- New locked test: `eval/locked_test.jsonl` (read-only when supported).",
                "",
                f"New train ids: {len(train_set)}",
                f"New locked test ids: {len(test_set)}",
                "",
            ]
        ),
        encoding="utf-8",
    )


def assert_valid_split(split: dict, rows: list[EvalRow]) -> None:
    train = set(split["train_ids"])
    test = set(split["locked_test_ids"])
    if train & test:
        raise AssertionError(f"overlap: {sorted(train & test)[:5]}")
    all_ids = {r.query_id for r in rows}
    if train | test != all_ids:
        missing = all_ids - (train | test)
        extra = (train | test) - all_ids
        raise AssertionError(f"coverage fail missing={list(missing)[:3]} extra={list(extra)[:3]}")
    by_group = Counter(r.group for r in rows)
    train_groups = Counter(r.group for r in rows if r.query_id in train)
    test_groups = Counter(r.group for r in rows if r.query_id in test)
    for g in by_group:
        if train_groups[g] < 1 or test_groups[g] < 1:
            raise AssertionError(f"group {g} missing from train or test")


def main() -> None:
    rows = load_rows()
    split = stratified_split(rows)
    assert_valid_split(split, rows)
    write_split(split, rows)
    print(
        json.dumps(
            {
                "train": len(split["train_ids"]),
                "locked_test": len(split["locked_test_ids"]),
                "groups_train": dict(
                    Counter(
                        r.group for r in rows if r.query_id in set(split["train_ids"])
                    )
                ),
                "groups_test": dict(
                    Counter(
                        r.group
                        for r in rows
                        if r.query_id in set(split["locked_test_ids"])
                    )
                ),
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
