from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Any


EVENT_STARTED = "started"
EVENT_FINISHED = "finished"
EVENT_FAILED = "failed"

VALID_EVENTS = (EVENT_STARTED, EVENT_FINISHED, EVENT_FAILED)


@dataclass
class NodeEvent:
    node_id: str
    event: str
    ts_ms: float
    latency_ms: float = 0.0
    cost_usd: float = 0.0
    error: str | None = None
    detail: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
