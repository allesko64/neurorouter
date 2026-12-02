from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


REQUIRED_FIELDS = (
    "difficulty",
    "domain",
    "risk",
    "length",
    "sensitive_data",
    "top_features",
)


class EstimatorError(Exception):
    def __init__(self, field: str, message: str) -> None:
        self.field = field
        super().__init__(f"estimator.{field}: {message}")


@dataclass
class Signals:
    difficulty: float
    domain: str
    risk: int
    length: int
    sensitive_data: int
    top_features: list[dict[str, Any]] = field(default_factory=list)
    question_type: str | None = None
    masked_text: str | None = None
    error: str | None = None

    def validate(self) -> None:
        missing = [name for name in REQUIRED_FIELDS if getattr(self, name, None) is None]
        if missing:
            raise EstimatorError(missing[0], f"missing required field(s): {missing}")
        if not (0.0 <= float(self.difficulty) <= 1.0):
            raise EstimatorError("difficulty", f"out of range: {self.difficulty}")
        if self.risk not in (0, 1):
            raise EstimatorError("risk", f"must be 0 or 1, got {self.risk}")
        if self.sensitive_data not in (0, 1):
            raise EstimatorError(
                "sensitive_data", f"must be 0 or 1, got {self.sensitive_data}"
            )
        if int(self.length) < 0:
            raise EstimatorError("length", f"negative length: {self.length}")
        if not isinstance(self.top_features, list):
            raise EstimatorError("top_features", "must be a list")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
