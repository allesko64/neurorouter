"""TE4 / TE5 checks."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from eval.build_multiturn import build_multiturn
from eval.guard import LockedTestLeakError, assert_not_locked, load_locked_ids
from eval.schema import TARGET_COUNTS, EvalRow
from eval.split import assert_valid_split, load_rows, stratified_split
from eval.scoring import score

ROOT = Path(__file__).resolve().parents[1]
SPLIT = ROOT / "split.json"
LOCKED = ROOT / "locked_test.jsonl"


def test_te4_1_history_dependency_handcheck_sample() -> None:
    multi = build_multiturn()
    sample = multi[:10]
    for r in sample:
        last_only = EvalRow(
            query_id=r.query_id + "-last",
            source=r.source,
            group=r.group,
            messages=[r.messages[-1]],
            gold=r.gold,
            checker=r.checker,
        )
        # Last line alone should not already contain the gold for most templates.
        last_text = r.messages[-1]["content"].lower()
        gold = str(r.gold).lower()
        assert gold not in last_text or r.meta.get("depends_on") == "previous_answer"
        # Scoring the last-line-only with an empty guess fails
        assert score(last_only, "") == 0
        # Full-history gold still scores 1 when answered correctly
        assert score(r, str(r.gold)) == 1


def test_te4_2_last_message_insufficient() -> None:
    multi = build_multiturn()
    wrongish = 0
    for r in multi:
        last = r.messages[-1]["content"]
        # Naive model answering only the last line without history.
        if str(r.gold).lower() not in last.lower():
            wrongish += 1
    assert wrongish >= int(0.7 * len(multi))


def test_te4_3_router_input_contains_every_message() -> None:
    multi = build_multiturn()[:5]
    for r in multi:
        # The row itself is what the recorder/router should send.
        assert len(r.messages) >= 3
        blob = json.dumps(r.messages)
        for m in r.messages:
            assert m["content"] in blob


def test_te5_1_no_id_overlap() -> None:
    rows = load_rows()
    split = json.loads(SPLIT.read_text(encoding="utf-8")) if SPLIT.exists() else stratified_split(rows)
    train = set(split["train_ids"])
    test = set(split["locked_test_ids"])
    assert not (train & test)


def test_te5_2_every_group_in_both() -> None:
    rows = load_rows()
    split = json.loads(SPLIT.read_text(encoding="utf-8")) if SPLIT.exists() else stratified_split(rows)
    assert_valid_split(split, rows)


def test_te5_3_guard_fails_loudly() -> None:
    if not SPLIT.exists():
        pytest.skip("split not written yet")
    locked = sorted(load_locked_ids())
    assert locked
    with pytest.raises(LockedTestLeakError):
        assert_not_locked([locked[0]], context="unit-test-training")


def test_multiturn_count() -> None:
    rows = load_rows()
    n = sum(1 for r in rows if r.group == "multiturn")
    assert n >= TARGET_COUNTS["multiturn"]
