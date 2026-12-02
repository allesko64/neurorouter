from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any

from app.executor.events import NodeEvent


@dataclass
class NodeResult:
    node_id: str
    type: str
    status: str
    output: Any = None
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RunRecord:
    prompt: str
    route: int | None = None
    nodes: dict[str, NodeResult] = field(default_factory=dict)
    events: list[NodeEvent] = field(default_factory=list)
    total_cost_usd: float = 0.0
    total_latency_ms: float = 0.0
    answer: str | None = None
    error: str | None = None

    def recompute_totals(self) -> None:
        self.total_cost_usd = sum(n.cost_usd for n in self.nodes.values())

    def to_dict(self) -> dict[str, Any]:
        return {
            "prompt": self.prompt,
            "route": self.route,
            "nodes": {k: v.to_dict() for k, v in self.nodes.items()},
            "events": [e.to_dict() for e in self.events],
            "total_cost_usd": self.total_cost_usd,
            "total_latency_ms": self.total_latency_ms,
            "answer": self.answer,
            "error": self.error,
        }
