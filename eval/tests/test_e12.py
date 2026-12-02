"""TE12 checks."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
RESULTS = REPO / "backend" / "bench" / "results" / "e12_report.json"
SLIDES = ROOT / "E12_SLIDES.md"
REPORT = ROOT / "E12_REPORT.md"
DASH_JSON = REPO / "frontend" / "public" / "benchmark_results.json"
DASH_HTML = REPO / "frontend" / "public" / "index.html"


@pytest.fixture(scope="module")
def payload():
    if not RESULTS.exists():
        pytest.skip("E12 not run")
    return json.loads(RESULTS.read_text(encoding="utf-8"))


def test_te12_1_slide_numbers_match_results(payload):
    text = SLIDES.read_text(encoding="utf-8")
    lt = payload["main_table"]["locked_test"]
    for key in ("always_small", "always_medium", "always_large", "neuroroute"):
        acc = f"{lt[key]['accuracy']:.3f}"
        cost = f"{lt[key]['mean_cost']:.6f}"
        assert acc in text, f"missing accuracy {acc} for {key}"
        assert cost in text, f"missing cost {cost} for {key}"
    live = payload["live_confirmation"]
    assert f"{live['live_accuracy']:.3f}" in text
    assert f"{live['replay_accuracy']:.3f}" in text


def test_te12_2_dashboard_offline(payload):
    assert DASH_JSON.exists()
    assert DASH_HTML.exists()
    dash = json.loads(DASH_JSON.read_text(encoding="utf-8"))
    assert dash.get("api_calls_required") is False
    html = DASH_HTML.read_text(encoding="utf-8")
    assert "benchmark_results.json" in html
    # No model / OpenAI / Groq endpoints in the dashboard page.
    assert not re.search(r"api\.(openai|groq)\.com", html, re.I)
    assert "call_model" not in html
    # Feed matches report headline / table acc
    assert abs(dash["strategies"]["locked_test"]["neuroroute"]["accuracy"]
               - payload["main_table"]["locked_test"]["neuroroute"]["accuracy"]) < 1e-12


def test_te12_3_limits_at_least_three(payload):
    assert len(payload["limits"]) >= 3
    report = REPORT.read_text(encoding="utf-8")
    assert "## E12.4 Limits" in report
    for lim in payload["limits"][:3]:
        assert lim["text"] in report
