"""TE9 checks for locked-test replay."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT.parent / "backend" / "bench" / "results" / "e9_locked_results.json"
FROZEN = ROOT.parent / "backend" / "artifacts" / "router_settings_e8_v1.json"
PARETO = ROOT.parent / "backend" / "bench" / "results" / "e9_pareto.html"


def test_te9_artifacts() -> None:
    if not RESULTS.exists():
        pytest.skip("E9 not run")
    assert FROZEN.exists()
    assert PARETO.exists()


def test_te9_2_uses_frozen_settings() -> None:
    if not RESULTS.exists():
        pytest.skip("E9 not run")
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    assert data["frozen_version"] == "e8_v1"
    assert data["frozen_settings"]["confidence_threshold"] == frozen["confidence_threshold"]
    assert data["frozen_settings"]["policy_thresholds"] == frozen["policy_thresholds"]


def test_te9_3_pareto_matches_table() -> None:
    if not RESULTS.exists():
        pytest.skip("E9 not run")
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    locked = data["locked_test"]
    table = locked["table"]
    by_name = {p["name"]: p for p in locked["pareto"]}
    assert abs(by_name["always_small"]["accuracy"] - table["always_small"]["accuracy"]) < 1e-12
    assert abs(by_name["always_large"]["accuracy"] - table["always_large"]["accuracy"]) < 1e-12
    neuro = by_name["neuroroute_budget_1.0"]
    assert abs(neuro["accuracy"] - table["neuroroute"]["accuracy"]) < 1e-12
    assert abs(neuro["mean_cost"] - table["neuroroute"]["mean_cost"]) < 1e-12


def test_te9_1_baselines_present() -> None:
    if not RESULTS.exists():
        pytest.skip("E9 not run")
    data = json.loads(RESULTS.read_text(encoding="utf-8"))
    for set_name in ("locked_test", "development_set"):
        b = data[set_name]["baselines"]
        assert set(b) >= {"always_small", "always_medium", "always_large"}
