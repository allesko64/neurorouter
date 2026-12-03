from __future__ import annotations

from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

import yaml

DEFAULT_CONFIG_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "confidence.yaml"
)


@dataclass(frozen=True)
class ConfidenceConfig:
    threshold: float = 0.55
    agreement_weight: float = 0.5
    verifier_weight: float = 0.5
    similarity_threshold: float = 0.85
    max_escalations: int = 2
    verifier_retries: int = 2


@dataclass
class ConfidenceScore:
    confidence: float
    agreement: float
    verifier: float
    threshold: float
    escalate: bool

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_confidence_config_from_mapping(raw: dict[str, Any] | None) -> ConfidenceConfig:
    data = raw or {}
    return ConfidenceConfig(
        threshold=float(data.get("threshold", 0.55)),
        agreement_weight=float(data.get("agreement_weight", 0.5)),
        verifier_weight=float(data.get("verifier_weight", 0.5)),
        similarity_threshold=float(data.get("similarity_threshold", 0.85)),
        max_escalations=int(data.get("max_escalations", 2)),
        verifier_retries=int(data.get("verifier_retries", 2)),
    )


def load_confidence_config(path: str | Path | None = None) -> ConfidenceConfig:
    cfg_path = Path(path) if path else DEFAULT_CONFIG_PATH
    raw: dict[str, Any] = {}
    if cfg_path.exists():
        with cfg_path.open(encoding="utf-8") as f:
            raw = yaml.safe_load(f) or {}
    return load_confidence_config_from_mapping(raw)


_CONFIG: ConfidenceConfig | None = None


def set_confidence_config(config: ConfidenceConfig) -> None:
    global _CONFIG
    _CONFIG = config


def get_confidence_config(
    path: str | Path | None = None, *, reload: bool = False
) -> ConfidenceConfig:
    global _CONFIG
    if _CONFIG is None or reload or path is not None:
        _CONFIG = load_confidence_config(path)
    return _CONFIG


def combine_confidence(
    agreement: float,
    verifier: float,
    *,
    config: ConfidenceConfig | None = None,
    threshold: float | None = None,
) -> ConfidenceScore:
    cfg = config or get_confidence_config()
    w_a = float(cfg.agreement_weight)
    w_v = float(cfg.verifier_weight)
    total = w_a + w_v
    if total <= 0:
        w_a, w_v, total = 0.5, 0.5, 1.0
    conf = (w_a * float(agreement) + w_v * float(verifier)) / total
    conf = max(0.0, min(1.0, conf))
    thr = float(cfg.threshold if threshold is None else threshold)
    return ConfidenceScore(
        confidence=conf,
        agreement=float(agreement),
        verifier=float(verifier),
        threshold=thr,
        escalate=conf < thr,
    )
