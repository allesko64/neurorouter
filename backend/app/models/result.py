from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


@dataclass
class ModelResult:
    text: str
    tokens_in: int
    tokens_out: int
    cost_usd: float
    latency_ms: float
    model_name: str
    error: str | None = None
    cached: bool = False
    tier: str | None = None

    @property
    def ok(self) -> bool:
        return self.error is None and bool(self.text)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_error(
        cls,
        *,
        error: str,
        model_name: str = "",
        tier: str | None = None,
        latency_ms: float = 0.0,
    ) -> ModelResult:
        return cls(
            text="",
            tokens_in=0,
            tokens_out=0,
            cost_usd=0.0,
            latency_ms=latency_ms,
            model_name=model_name,
            error=error,
            cached=False,
            tier=tier,
        )
