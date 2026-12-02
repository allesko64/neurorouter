"""TE10 checks."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT.parent / "backend" / "bench" / "results" / "e10_router_checks.json"


@pytest.fixture(scope="module")
def payload():
    if not RESULTS.exists():
        pytest.skip("E10 not run")
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def test_te10_1_cost_rises(payload):
    assert payload["budget_dial"]["pass_te10_1"] is True
    b = payload["budget_dial"]["budgets"]
    assert b["0.0"]["mean_cost"] <= b["1.0"]["mean_cost"]


def test_te10_2_risk_floor(payload):
    assert payload["risk_floor"]["pass_te10_2"] is True
    for rate in payload["risk_floor"]["risk_route_rate"].values():
        assert abs(float(rate) - 1.0) < 1e-12


def test_te10_3_broken_classifier(payload):
    assert payload["broken_classifier"]["pass_te10_3"] is True


def test_te10_4_confidence_both_numbers(payload):
    assert payload["confidence"]["pass_te10_4"] is True
    assert payload["confidence"]["small_accuracy_when_agree"] is not None
    assert payload["confidence"]["small_accuracy_when_disagree"] is not None


def test_te10_5_overhead_p50_p99(payload):
    oh = payload["routes"]["overhead_ms"]
    assert oh["p50"] is not None and oh["p99"] is not None
    assert oh["p99"] >= oh["p50"]
