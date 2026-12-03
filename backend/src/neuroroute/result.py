"""Public result object returned by NeuroRoute.run / arun."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RouteResult:
    answer: str
    route: int
    cost: float
    latency_ms: float
    confidence: float
    reason: str
    rule: str | None = None
    escalations: int = 0
    agreement: float | None = None
    verifier: float | None = None

    @classmethod
    def from_confidence_run(cls, run: Any) -> RouteResult:
        return cls(
            answer=str(getattr(run, "answer", "") or ""),
            route=int(getattr(run, "final_route", 0) or 0),
            cost=float(getattr(run, "total_cost_usd", 0.0) or 0.0),
            latency_ms=float(getattr(run, "total_latency_ms", 0.0) or 0.0),
            confidence=float(getattr(run, "confidence", 0.0) or 0.0),
            reason=str(getattr(run, "reason", "") or ""),
            rule=getattr(run, "rule", None),
            escalations=int(getattr(run, "escalations", 0) or 0),
            agreement=(
                float(run.agreement)
                if getattr(run, "agreement", None) is not None
                else None
            ),
            verifier=(
                float(run.verifier)
                if getattr(run, "verifier", None) is not None
                else None
            ),
        )
