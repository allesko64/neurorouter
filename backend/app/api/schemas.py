from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator


class RouteRequest(BaseModel):
    text: str = Field(..., min_length=1, description="User query text")
    budget: float = Field(
        1.0,
        ge=0.0,
        le=1.0,
        description="Compute budget in [0, 1]",
    )

    @field_validator("text")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("text must be non-empty")
        return cleaned


class RouteResponse(BaseModel):
    answer: str | None = None
    route: int | None = None
    cost: float = 0.0
    latency: float = 0.0
    reason: str
    confidence: float | None = None
    rule: str | None = None
    escalations: int = 0
    request_id: str
    nodes: list[dict[str, Any]] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    error: str | None = None
    overhead_ms: float = 0.0


class BenchmarkRunRequest(BaseModel):
    n: int = Field(5, ge=1, le=50, description="Sample size for the live demo run")
    budget: float = Field(1.0, ge=0.0, le=1.0)
    threshold: float = Field(0.55, ge=0.0, le=1.0)


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "neuroroute"
