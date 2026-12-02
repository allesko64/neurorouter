"""TE3 scorer checks."""

from __future__ import annotations

import json
from pathlib import Path

from eval.loaders.humaneval import load_humaneval
from eval.schema import EvalRow
from eval.scoring import score, score_exact, score_unit_test

ROOT = Path(__file__).resolve().parents[1]
ROWS = ROOT / "rows.jsonl"


def _sample_rows() -> list[EvalRow]:
    rows = []
    with ROWS.open(encoding="utf-8") as f:
        for line in f:
            rows.append(EvalRow.from_dict(json.loads(line)))
    return rows


def test_te3_1_exact_known_correct_and_wrong() -> None:
    rows = [r for r in _sample_rows() if r.checker == "exact"][:5]
    assert len(rows) == 5
    for r in rows:
        assert score(r, str(r.gold)) == 1
        assert score(r, "DEFINITELY_WRONG_ZZZ_99999") == 0

    # Maths-style normalisation
    maths = next(r for r in _sample_rows() if r.group == "maths")
    assert score(maths, f"The answer is {maths.gold}.") == 1
    assert score(maths, str(int(maths.gold) + 7)) == 0


def test_te3_1_more_exact_pairs() -> None:
    # Five synthetic correct / wrong pairs beyond dataset samples.
    golds = ["Paris", "42", "True", "False", "Michio Sugeno"]
    for g in golds:
        row = EvalRow(
            query_id=f"syn-{g}",
            source="syn",
            group="facts",
            messages=[{"role": "user", "content": "q"}],
            gold=g,
            checker="exact",
        )
        assert score_exact(g, g) == 1
        assert score(row, g) == 1
        assert score(row, "nope") == 0


def test_te3_2_code_scorer_broken_is_zero() -> None:
    he = load_humaneval()[0]
    broken = "def " + he.gold["entry_point"] + "(*args, **kwargs):\n    return None\n"
    # Ensure prompt+broken fails tests
    assert score_unit_test(broken, he.gold) == 0
    assert score(he, broken) == 0


def test_te3_2_code_scorer_canonical_passes() -> None:
    he = load_humaneval()[0]
    good = he.gold["prompt"] + he.gold["canonical_solution"]
    assert score_unit_test(good, he.gold) == 1
    assert score(he, good) == 1


def test_te3_3_infinite_loop_times_out() -> None:
    he = load_humaneval()[0]
    loop = (
        he.gold["prompt"]
        + "    while True:\n"
        + "        pass\n"
    )
    assert score_unit_test(loop, he.gold, timeout_s=0.5) == 0


def test_te3_4_rescore_identical() -> None:
    rows = _sample_rows()[:20]
    answers = []
    for r in rows:
        if r.checker == "unit_test":
            answers.append(r.gold["prompt"] + (r.gold.get("canonical_solution") or "pass"))
        else:
            answers.append(str(r.gold))
    first = [score(r, a) for r, a in zip(rows, answers)]
    second = [score(r, a) for r, a in zip(rows, answers)]
    assert first == second
