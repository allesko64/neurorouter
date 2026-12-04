from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.safety.validation import MAX_QUERY_LENGTH, validate_query_text


class RouteRequest(BaseModel):
    text: str = Field(
        ...,
        min_length=1,
        max_length=MAX_QUERY_LENGTH,
        description="User query text",
    )
    budget: float = Field(
        1.0,
        ge=0.0,
        le=1.0,
        description="Compute budget in [0, 1]",
    )

    @field_validator("text")
    @classmethod
    def text_not_blank(cls, value: str) -> str:
        return validate_query_text(value)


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
    # Stretch S2 — feature contributions for the why-this-route chart
    top_features: list[dict[str, Any]] = Field(default_factory=list)
    difficulty: float | None = None
    risk: int | None = None


class BenchmarkRunRequest(BaseModel):
    n: int = Field(5, ge=1, le=50, description="Sample size for the live demo run")
    budget: float = Field(1.0, ge=0.0, le=1.0)
    threshold: float = Field(0.55, ge=0.0, le=1.0)


class HealthResponse(BaseModel):
    status: str = "ok"
    service: str = "neuroroute"


class FeedbackRequest(BaseModel):
    request_id: str = Field(..., min_length=1)
    rating: str = Field(..., description="good or bad")
    note: str | None = None

    @field_validator("rating")
    @classmethod
    def rating_ok(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in {"good", "bad"}:
            raise ValueError("rating must be 'good' or 'bad'")
        return cleaned


class FeedbackResponse(BaseModel):
    ok: bool = True
    feedback: dict[str, Any]
