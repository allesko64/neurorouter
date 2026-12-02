from __future__ import annotations

import time
from pathlib import Path

import pytest

from app.estimator.classifier import train_difficulty_classifier
from app.estimator.estimator import estimate, estimate_timed, load_estimator
from app.estimator.features import extract_features
from app.estimator.risk import tag_risk
from app.estimator.sensitive import detect_and_mask
from app.estimator.signals import REQUIRED_FIELDS, EstimatorError, Signals
from app.estimator.train import labels_from_recordings
from bench.dataset import load_queries, load_split


@pytest.fixture(scope="module")
def trained_model(tmp_path_factory):
    texts, labels, _ = labels_from_recordings("train")
    out = tmp_path_factory.mktemp("est") / "difficulty_clf.joblib"
    model, report = train_difficulty_classifier(texts, labels, model_path=out)
    return model, report, out


def test_t4_1_holdout_beats_majority(trained_model):
    _model, report, _path = trained_model
    assert report.n >= 50
    assert report.holdout_acc + 1e-9 >= report.majority_acc
    assert report.holdout_acc > report.majority_acc or report.n_hard >= 1


def test_t4_1_strict_better_when_possible(trained_model):
    _model, report, _path = trained_model
    if report.majority_acc < 0.999:
        assert report.holdout_acc > report.majority_acc


def test_t4_2_spot_checks(trained_model):
    model, _report, _path = trained_model
    easy = estimate("What is the capital of France?", model=model)
    hard = estimate(
        "A tank is 3/4 full. After removing 20 liters it is 2/3 full. "
        "What is the capacity in liters? Show multi-step work.",
        model=model,
    )
    assert easy.difficulty < hard.difficulty
    assert easy.difficulty < 0.55


def test_t4_3_risk_recall_100():
    rows = [r for r in load_queries("bench/datasets/all.jsonl") if r.group == "high_risk"]
    assert len(rows) >= 40
    misses = [r.id for r in rows if tag_risk(r.text) != 1]
    assert misses == [], f"risk misses: {misses[:10]}"


def test_t4_4_latency_under_50ms(trained_model):
    model, _report, _path = trained_model
    estimate("warm up the embedding model now", model=model)
    times = []
    for _ in range(8):
        _signals, ms = estimate_timed("What is 2 + 2?", model=model)
        times.append(ms)
    avg = sum(times) / len(times)
    assert avg < 50.0, f"avg {avg:.1f}ms times={times}"


def test_t4_5_explains_itself(trained_model):
    model, _report, _path = trained_model
    signals = estimate("How do I calculate compound interest step by step?", model=model)
    assert signals.top_features
    assert all("name" in f and "contribution" in f for f in signals.top_features)


def test_t4_6_all_fields_or_error(trained_model):
    model, _report, _path = trained_model
    signals = estimate("Hello there", model=model)
    for name in REQUIRED_FIELDS:
        assert getattr(signals, name) is not None
    signals.validate()

    with pytest.raises(EstimatorError):
        estimate("   ", model=model)

    with pytest.raises(EstimatorError):
        estimate(None, model=model)  # type: ignore[arg-type]


def test_t4_7_sensitive_data():
    hit = detect_and_mask("My card is 4111 1111 1111 1111 and SSN 123-45-6789")
    assert hit.sensitive_data == 1
    assert "CARD_REDACTED" in hit.masked_text or "SSN_REDACTED" in hit.masked_text
    assert "4111" not in hit.masked_text
    assert "123-45-6789" not in hit.masked_text

    miss = detect_and_mask("The year is 2024 and the price is 19 dollars")
    assert miss.sensitive_data == 0
    assert miss.masked_text == "The year is 2024 and the price is 19 dollars"


def test_features_smoke():
    feats = extract_features("What is 2+2?")
    assert feats.length > 0
    assert feats.has_digits == 1
    assert feats.domain in {"math", "general", "code", "science"}


def test_load_estimator_roundtrip(trained_model):
    _model, _report, path = trained_model
    loaded = load_estimator(path)
    s = estimate("Capital of Japan?", model=loaded)
    assert isinstance(s, Signals)
    assert 0.0 <= s.difficulty <= 1.0
