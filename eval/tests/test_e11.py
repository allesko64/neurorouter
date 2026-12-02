"""TE11 checks."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT.parent / "backend" / "bench" / "results" / "e11_live_confirm.json"
SAMPLE = ROOT / "e11_sample_ids.json"


@pytest.fixture(scope="module")
def payload():
    if not RESULTS.exists():
        pytest.skip("E11 not run")
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def test_sample_mix():
    assert SAMPLE.exists()
    meta = json.loads(SAMPLE.read_text(encoding="utf-8"))
    assert meta["n"] >= 90
    assert len(meta["group_counts"]) >= 5
    assert set(meta["group_counts"]) >= {"logic", "maths", "code", "facts", "multiturn"}


def test_te11_compare_block(payload):
    assert "compare" in payload and payload["compare"]
    c = payload["compare"]
    assert "accuracy" in c and "mean_cost" in c
    # Flags must match the recorded gaps / tolerances.
    assert c["pass_te11_1"] == (abs(c["accuracy"]["gap"]) <= c["accuracy"]["tol"] + 1e-12)
    assert c["pass_te11_2"] == (abs(c["mean_cost"]["rel_gap"]) <= c["mean_cost"]["tol"] + 1e-12)


def test_te11_1_or_te11_3(payload):
    """Accuracy within ~3pp, or TE11.3 fallback documented."""
    c = payload["compare"]
    if c["pass_te11_1"]:
        assert abs(c["accuracy"]["gap"]) <= c["accuracy"]["tol"] + 1e-12
    else:
        assert c["pass_te11_3_needed"] is True
        assert any("both runs" in n.lower() or "re-record" in n.lower() for n in payload["notes"])


def test_te11_2_or_te11_3(payload):
    """Cost within ~10%, or TE11.3 fallback documented."""
    c = payload["compare"]
    if c["pass_te11_2"]:
        assert abs(c["mean_cost"]["rel_gap"]) <= c["mean_cost"]["tol"] + 1e-12
    else:
        assert c["pass_te11_3_needed"] is True
        assert any("both runs" in n.lower() or "re-record" in n.lower() for n in payload["notes"])
