from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from app.estimator.classifier import (
    DEFAULT_MODEL_PATH,
    DifficultyModel,
    load_difficulty_classifier,
)
from app.estimator.features import extract_features
from app.estimator.risk import tag_risk
from app.estimator.sensitive import detect_and_mask
from app.estimator.signals import EstimatorError, Signals

_model: DifficultyModel | None = None


def load_estimator(path: str | Path | None = None) -> DifficultyModel:
    global _model
    _model = load_difficulty_classifier(path)
    return _model


def get_model() -> DifficultyModel:
    global _model
    if _model is None:
        _model = load_difficulty_classifier()
    return _model


def estimate(text: str, *, model: DifficultyModel | None = None) -> Signals:
    if text is None:
        raise EstimatorError("text", "text is None")
    raw = str(text)
    if not raw.strip():
        raise EstimatorError("text", "text is empty")

    try:
        feats = extract_features(raw)
    except Exception as exc:
        raise EstimatorError("features", str(exc)) from exc

    try:
        risk = tag_risk(raw)
    except Exception as exc:
        raise EstimatorError("risk", str(exc)) from exc

    try:
        sens = detect_and_mask(raw)
    except Exception as exc:
        raise EstimatorError("sensitive_data", str(exc)) from exc

    try:
        clf = model or get_model()
        difficulty, top = clf.predict_proba(raw)
    except Exception as exc:
        raise EstimatorError("difficulty", str(exc)) from exc

    if feats.domain is None or feats.domain == "":
        raise EstimatorError("domain", "domain missing")

    signals = Signals(
        difficulty=float(difficulty),
        domain=str(feats.domain),
        risk=int(risk),
        length=int(feats.length),
        sensitive_data=int(sens.sensitive_data),
        top_features=list(top),
        question_type=str(feats.question_type),
        masked_text=sens.masked_text,
        error=None,
    )
    signals.validate()
    return signals


def estimate_timed(text: str, **kwargs: Any) -> tuple[Signals, float]:
    t0 = time.perf_counter()
    signals = estimate(text, **kwargs)
    return signals, (time.perf_counter() - t0) * 1000


def model_path() -> Path:
    return DEFAULT_MODEL_PATH
