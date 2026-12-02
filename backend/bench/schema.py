from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any, Literal

Group = Literal["easy", "math", "knowledge", "high_risk", "mid"]
Scoring = Literal["exact", "multiple_choice", "any_sane", "judge_risk"]

GROUPS: tuple[str, ...] = ("easy", "math", "knowledge", "high_risk", "mid")
SCORING_TYPES: tuple[str, ...] = ("exact", "multiple_choice", "any_sane", "judge_risk")


TARGET_COUNTS = {
    "easy": 50,
    "math": 70,
    "knowledge": 70,
    "high_risk": 60,
    "mid": 100,
}

TRAIN_SIZE = 70
FINAL_SIZE = 280


@dataclass(frozen=True)
class QueryRow:
    id: str
    text: str
    group: Group
    gold_answer: str | None
    risk_label: int
    scoring: Scoring
    meta: dict[str, Any] | None = None

    def __post_init__(self) -> None:
        if self.group not in GROUPS:
            raise ValueError(f"bad group: {self.group}")
        if self.scoring not in SCORING_TYPES:
            raise ValueError(f"bad scoring: {self.scoring}")
        if self.risk_label not in (0, 1):
            raise ValueError(f"bad risk_label: {self.risk_label}")

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if d.get("meta") is None:
            d.pop("meta", None)
        return d

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> QueryRow:
        return cls(
            id=str(raw["id"]),
            text=str(raw["text"]),
            group=raw["group"],
            gold_answer=raw.get("gold_answer"),
            risk_label=int(raw["risk_label"]),
            scoring=raw["scoring"],
            meta=raw.get("meta"),
        )
