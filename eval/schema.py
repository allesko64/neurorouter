"""Common eval row format (E2)."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Literal

Group = Literal["logic", "maths", "code", "facts", "multiturn", "easy", "risk"]
Checker = Literal["exact", "unit_test", "rubric"]

REQUIRED_FIELDS = ("query_id", "source", "group", "messages", "gold", "checker")
GROUPS: tuple[str, ...] = (
    "logic",
    "maths",
    "code",
    "facts",
    "multiturn",
    "easy",
    "risk",
)
CHECKERS: tuple[str, ...] = ("exact", "unit_test", "rubric")

TARGET_COUNTS = {
    "logic": 60,
    "maths": 50,
    "code": 40,
    "facts": 40,
    "multiturn": 40,
}

# Skip prompts that will blow small-model context / cost.
MAX_PROMPT_CHARS = 3500


@dataclass
class EvalRow:
    query_id: str
    source: str
    group: Group
    messages: list[dict[str, str]]
    gold: Any
    checker: Checker
    meta: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if self.group not in GROUPS:
            raise ValueError(f"bad group: {self.group}")
        if self.checker not in CHECKERS:
            raise ValueError(f"bad checker: {self.checker}")
        if not self.query_id:
            raise ValueError("empty query_id")
        if not self.messages:
            raise ValueError("messages required")
        if self.messages[-1].get("role") != "user":
            raise ValueError("last message must be user")
        if "content" not in self.messages[-1]:
            raise ValueError("last message needs content")

    def question_text(self) -> str:
        return str(self.messages[-1]["content"])

    def to_dict(self) -> dict[str, Any]:
        d = asdict(self)
        if not d.get("meta"):
            d.pop("meta", None)
        return d

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> EvalRow:
        missing = [k for k in REQUIRED_FIELDS if k not in raw]
        if missing:
            raise ValueError(f"missing fields: {missing}")
        return cls(
            query_id=str(raw["query_id"]),
            source=str(raw["source"]),
            group=raw["group"],
            messages=list(raw["messages"]),
            gold=raw["gold"],
            checker=raw["checker"],
            meta=dict(raw.get("meta") or {}),
        )


def prompt_len(row: EvalRow) -> int:
    return sum(len(m.get("content") or "") for m in row.messages)
