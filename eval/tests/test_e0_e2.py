"""TE0 / TE1 / TE2 checks for the hard-eval set."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

import pytest

from eval.build_rows import build, fingerprint, load_old_texts, norm_text, write_rows
from eval.loaders import load_aime, load_bbh, load_humaneval, load_simpleqa
from eval.schema import REQUIRED_FIELDS, TARGET_COUNTS, EvalRow

ROOT = Path(__file__).resolve().parents[1]
E0 = ROOT / "E0.md"
SOURCES = ROOT / "SOURCES.md"
SEED = ROOT / "seed.txt"
ROWS = ROOT / "rows.jsonl"


def test_te0_1_every_group_documented() -> None:
    text = E0.read_text(encoding="utf-8").lower()
    for group in ("logic", "maths", "code", "facts", "multiturn"):
        assert group in text
    assert "exact" in text
    assert "unit_test" in text
    assert "rows.jsonl" in text


def test_te1_1_sources_have_link_and_license() -> None:
    text = SOURCES.read_text(encoding="utf-8")
    assert "https://" in text
    assert re.search(r"mit|maa|license", text, re.I)
    for name in ("BBH", "HumanEval", "SimpleQA", "AIME"):
        assert name.lower() in text.lower() or name in text


def test_te1_2_raw_files_load() -> None:
    assert len(load_bbh()) >= TARGET_COUNTS["logic"]
    assert len(load_aime()) >= TARGET_COUNTS["maths"]
    assert len(load_humaneval()) >= TARGET_COUNTS["code"]
    assert len(load_simpleqa()) >= TARGET_COUNTS["facts"]
    # CSV parses
    with (ROOT / "raw" / "simpleqa" / "simple_qa_test_set.csv").open(
        encoding="utf-8", newline=""
    ) as f:
        rows = list(csv.DictReader(f))
    assert len(rows) > 1000


def test_te1_3_group_targets_after_filter() -> None:
    rows = build()
    by = {g: 0 for g in ("logic", "maths", "code", "facts")}
    for r in rows:
        by[r.group] = by.get(r.group, 0) + 1
    for g, n in TARGET_COUNTS.items():
        if g == "multiturn":
            continue
        assert by[g] >= n, f"{g}: {by[g]} < {n}"


def test_te2_1_required_fields() -> None:
    if not ROWS.exists():
        write_rows(build())
    with ROWS.open(encoding="utf-8") as f:
        for i, line in enumerate(f, 1):
            obj = json.loads(line)
            for key in REQUIRED_FIELDS:
                assert key in obj, f"line {i} missing {key}"
            EvalRow.from_dict(obj)  # validates shape


def test_te2_2_query_ids_unique() -> None:
    if not ROWS.exists():
        write_rows(build())
    ids = []
    with ROWS.open(encoding="utf-8") as f:
        for line in f:
            ids.append(json.loads(line)["query_id"])
    assert len(ids) == len(set(ids))


def test_te2_3_no_exact_dup_against_old() -> None:
    old_exact = load_old_texts()
    rows = build()
    for r in rows:
        assert norm_text(r.question_text()) not in old_exact


def test_te2_4_seed_reproducible() -> None:
    seed = int(SEED.read_text(encoding="utf-8").strip())
    a = [r.query_id for r in build(seed)]
    b = [r.query_id for r in build(seed)]
    assert a == b
    # Fingerprints also stable
    assert [fingerprint(r.question_text()) for r in build(seed)] == [
        fingerprint(r.question_text()) for r in build(seed)
    ]
