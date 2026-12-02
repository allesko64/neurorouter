from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Passage:
    id: str
    text: str
    title: str | None = None
    score: float | None = None
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RetrievalResult:
    query: str
    passages: list[Passage]
    latency_ms: float

    @property
    def texts(self) -> list[str]:
        return [p.text for p in self.passages]

    @property
    def sources(self) -> list[dict[str, Any]]:
        return [
            {
                "id": p.id,
                "title": p.title or p.id,
                "snippet": p.text[:220],
                "score": p.score,
            }
            for p in self.passages
        ]

    def to_dict(self) -> dict[str, Any]:
        return {
            "query": self.query,
            "passages": [p.to_dict() for p in self.passages],
            "texts": self.texts,
            "sources": self.sources,
            "latency_ms": self.latency_ms,
        }
