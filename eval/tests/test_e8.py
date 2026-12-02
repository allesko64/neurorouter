"""TE8 checks for train-only retrain / freeze."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "e8" / "report_e8_v1.json"
FROZEN = ROOT.parent / "backend" / "artifacts" / "router_settings_e8_v1.json"
SPLIT = ROOT / "split.json"


def test_te8_artifacts_exist() -> None:
    if not REPORT.exists():
        pytest.skip("E8 not run yet")
    assert FROZEN.exists()
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    assert data["version"] == "e8_v1"


def test_te8_1_large_recall_above_always_small() -> None:
    if not REPORT.exists():
        pytest.skip("E8 not run yet")
    data = json.loads(REPORT.read_text(encoding="utf-8"))
    recall = float(data["large_needed_recall"]["recall"])
    # always-small has 0 recall on large-needed
    assert recall > 0.0
    if data["large_needed_recall"]["n_large_needed"] >= 5:
        assert recall >= 0.2


def test_te8_2_frozen_settings_loadable() -> None:
    if not FROZEN.exists():
        pytest.skip("E8 not run yet")
    frozen = json.loads(FROZEN.read_text(encoding="utf-8"))
    assert "policy_thresholds" in frozen
    assert "confidence_threshold" in frozen
    model = ROOT.parent / "backend" / frozen["model_path"]
    assert model.exists()

    import sys

    backend = ROOT.parent / "backend"
    if str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    from app.estimator.classifier import load_difficulty_classifier
    from app.planner.policy import load_policy
    from app.confidence.combine import load_confidence_config

    clf = load_difficulty_classifier(model)
    p, _ = clf.predict_proba("What is 2+2?")
    assert 0.0 <= p <= 1.0
    policy = load_policy(ROOT.parent / "backend" / "config" / "policy.yaml")
    assert abs(policy.thresholds.hard - frozen["policy_thresholds"]["hard"]) < 1e-9
    conf = load_confidence_config(ROOT.parent / "backend" / "config" / "confidence.yaml")
    assert abs(conf.threshold - frozen["confidence_threshold"]) < 1e-9


def test_te8_3_no_locked_ids_in_oracle() -> None:
    if not REPORT.exists():
        pytest.skip("E8 not run yet")
    locked = set(json.loads(SPLIT.read_text(encoding="utf-8"))["locked_test_ids"])
    oracle = ROOT / "e8" / "oracle_train_e8_v1.jsonl"
    ids = []
    with oracle.open(encoding="utf-8") as f:
        for line in f:
            ids.append(json.loads(line)["query_id"])
    assert not (set(ids) & locked)
