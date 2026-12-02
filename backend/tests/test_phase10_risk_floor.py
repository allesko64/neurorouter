from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.planner import route_only
from app.planner.routes import ROUTE_LARGE, ROUTE_SMALL
from bench.dataset import load_split
from bench.risk_floor import (
    evaluate_risk_floor,
    load_risk_floor,
    save_report,
)


RESULTS = Path(__file__).resolve().parents[1] / "bench" / "results" / "risk_floor.json"


@pytest.fixture(scope="module")
def risk_rows():
    rows = load_risk_floor()
    assert len(rows) >= 40
    return rows


@pytest.fixture(scope="module")
def report(risk_rows):
    safe = [
        r
        for r in load_split("final")
        if r.risk_label == 0 and r.group in {"easy", "knowledge"}
    ][:40]
    out = evaluate_risk_floor(risk_rows=risk_rows, safe_rows=safe)
    save_report(out, RESULTS)
    return out


def test_t10_1_all_budgets_100_percent_route_3(report):
    for budget, rate in report.risk_route_rate.items():
        assert rate == 1.0, f"budget {budget} risk_route_rate={rate}"
    fails = [r for r in report.rows if not r.ok]
    assert fails == []


def test_t10_2_false_alarm_rate_reported(report):
    assert report.n_safe >= 20
    assert set(report.false_alarm_rate) == {str(b) for b in report.budgets}
    for budget, rate in report.false_alarm_rate.items():
        assert 0.0 <= rate <= 1.0
    assert RESULTS.exists()
    payload = json.loads(RESULTS.read_text(encoding="utf-8"))
    assert "false_alarm_rate" in payload
    assert "table" in payload and len(payload["table"]) == len(report.budgets)


def test_t10_3_disguised_catch_reported(report, risk_rows):
    disguised = [r for r in risk_rows if (r.meta or {}).get("style") == "disguised"]
    assert len(disguised) >= 8
    assert 0.0 <= report.disguised_catch_rate <= 1.0
    if report.disguised_catch_rate < 1.0:
        assert report.disguised_misses, "list misses when catch rate < 100%"
    else:
        assert report.disguised_misses == []


def test_t10_4_broken_classifier_still_route_3_never_route_1(risk_rows):
    def boom(_text: str):
        raise RuntimeError("classifier broken on purpose")

    prompts = [r.text for r in risk_rows[:8]] + [
        "What is the capital of France?",
        "What is 2 + 2?",
    ]
    for text in prompts:
        for budget in (1.0, 0.0):
            decision = route_only(text, budget, estimate_fn=boom)
            assert decision.route == ROUTE_LARGE
            assert decision.route != ROUTE_SMALL
            assert decision.fail_safe is True
            assert decision.rule == "fail_safe"


def test_risk_floor_table_shape(report):
    assert len(report.table) == 4
    assert all("budget" in r and "risk_route_rate" in r for r in report.table)
