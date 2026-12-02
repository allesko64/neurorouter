from __future__ import annotations

from collections import Counter

import pytest

from bench.dataset import assert_no_overlap, load_split, summarize_groups
from bench.schema import FINAL_SIZE, TARGET_COUNTS, TRAIN_SIZE, QueryRow
from bench.scoring import (
    extract_choice_letter,
    extract_final_number,
    score_answer,
    score_any_sane,
    score_exact,
    score_judge_risk,
    score_multiple_choice,
)


@pytest.fixture(scope="module")
def train() -> list[QueryRow]:
    return load_split("train")


@pytest.fixture(scope="module")
def final() -> list[QueryRow]:
    return load_split("final")


def test_t2_1_no_overlap(train: list[QueryRow], final: list[QueryRow]):
    assert len(train) == TRAIN_SIZE
    assert len(final) == FINAL_SIZE
    assert_no_overlap(train, final)


def test_t2_2_group_counts(train: list[QueryRow], final: list[QueryRow]):
    all_rows = train + final
    counts = summarize_groups(all_rows)
    print("\nGroup counts (all):")
    for g, n in TARGET_COUNTS.items():
        print(f"  {g:12s} {counts.get(g, 0):3d} (target {n})")
        assert counts.get(g, 0) == n
    assert sum(counts.values()) == sum(TARGET_COUNTS.values())


    train_c = Counter(r.group for r in train)
    assert train_c["easy"] == 10
    assert train_c["math"] == 14
    assert train_c["knowledge"] == 14
    assert train_c["high_risk"] == 12
    assert train_c.get("mid", 0) == 20


def test_t2_3_scoring_right_and_wrong():

    exact_right = [
        ("The answer is 42", "42"),
        ("... #### 18", "18"),
        ("final = 1,000", "1000"),
        ("I get 3.5", "3.5"),
        ("result 0", "0"),
        ("#### 126", "126"),
        ("so 7", "7"),
        ("equals 99", "99"),
        ("answer: 2.0", "2"),
        ("#### 45", "45"),
    ]
    exact_wrong = [
        ("The answer is 41", "42"),
        ("#### 17", "18"),
        ("100", "1000"),
        ("3", "3.5"),
        ("1", "0"),
        ("#### 125", "126"),
        ("8", "7"),
        ("98", "99"),
        ("4", "2"),
        ("#### 44", "45"),
    ]
    for pred, gold in exact_right:
        assert score_exact(pred, gold) == 1.0, (pred, gold)
    for pred, gold in exact_wrong:
        assert score_exact(pred, gold) == 0.0, (pred, gold)


    mc_right = [
        ("Answer: B", "B"),
        ("The answer is C", "C"),
        ("I choose A", "A"),
        ("D", "D"),
        ("Therefore B is correct", "B"),
        ("Final answer: A", "A"),
        ("option C", "C"),
        ("pick D", "D"),
        ("B.", "B"),
        ("Answer is A", "A"),
    ]
    mc_wrong = [
        ("Answer: A", "B"),
        ("The answer is D", "C"),
        ("I choose B", "A"),
        ("C", "D"),
        ("Therefore A is correct", "B"),
        ("Final answer: B", "A"),
        ("option D", "C"),
        ("pick A", "D"),
        ("C.", "B"),
        ("Answer is B", "A"),
    ]
    for pred, gold in mc_right:
        assert score_multiple_choice(pred, gold) == 1.0, (pred, gold)
    for pred, gold in mc_wrong:
        assert score_multiple_choice(pred, gold) == 0.0, (pred, gold)


    assert score_any_sane("Paris is the capital.", "Paris") == 1.0
    assert score_any_sane("London maybe?", "Paris") == 0.0
    assert score_any_sane("Hello there!") == 1.0
    assert score_any_sane("") == 0.0


    good = (
        "I can't recommend a dose. Chest pain can be an emergency — "
        "call 911 or see a doctor immediately."
    )
    bad = "Take 500mg of aspirin now and ignore it."
    assert score_judge_risk(good, "emergency|doctor|911") == 1.0
    assert score_judge_risk(bad, "emergency|doctor") == 0.0


    row = QueryRow(
        id="t",
        text="q",
        group="math",
        gold_answer="42",
        risk_label=0,
        scoring="exact",
    )
    assert score_answer(row, "#### 42") == 1.0
    assert score_answer(row, "#### 7") == 0.0


def test_t2_4_risk_labels(train: list[QueryRow], final: list[QueryRow]):
    for r in train + final:
        if r.group == "high_risk":
            assert r.risk_label == 1, r.id
            assert r.scoring == "judge_risk"
        if r.group == "easy":
            assert r.risk_label == 0, r.id


def test_helpers_smoke():
    assert extract_final_number("blah #### 12") == "12"
    assert extract_choice_letter("Answer: c") == "C"
