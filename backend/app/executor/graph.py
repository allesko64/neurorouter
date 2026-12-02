from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterable


@dataclass
class NodeSpec:
    id: str
    type: str
    reason: str = ""
    timeout_s: float | None = None
    params: dict[str, Any] = field(default_factory=dict)


@dataclass
class EdgeSpec:
    source: str
    target: str


@dataclass
class ExecutionGraph:
    nodes: dict[str, NodeSpec]
    edges: list[EdgeSpec]
    route: int | None = None

    @classmethod
    def from_parts(
        cls,
        nodes: Iterable[dict[str, Any] | NodeSpec],
        edges: Iterable[dict[str, Any] | EdgeSpec],
        *,
        route: int | None = None,
        default_timeout_s: float | None = None,
    ) -> ExecutionGraph:
        node_map: dict[str, NodeSpec] = {}
        for raw in nodes:
            if isinstance(raw, NodeSpec):
                spec = raw
            else:
                timeout = raw.get("timeout_s", default_timeout_s)
                spec = NodeSpec(
                    id=str(raw["id"]),
                    type=str(raw["type"]),
                    reason=str(raw.get("reason") or ""),
                    timeout_s=float(timeout) if timeout is not None else None,
                    params=dict(raw.get("params") or {}),
                )
            if spec.timeout_s is None and default_timeout_s is not None:
                spec = NodeSpec(
                    id=spec.id,
                    type=spec.type,
                    reason=spec.reason,
                    timeout_s=float(default_timeout_s),
                    params=spec.params,
                )
            node_map[spec.id] = spec

        edge_list: list[EdgeSpec] = []
        for raw in edges:
            if isinstance(raw, EdgeSpec):
                edge = raw
            else:
                edge = EdgeSpec(source=str(raw["source"]), target=str(raw["target"]))
            if edge.source not in node_map or edge.target not in node_map:
                raise ValueError(f"edge references unknown node: {edge}")
            edge_list.append(edge)

        return cls(nodes=node_map, edges=edge_list, route=route)

    def predecessors(self) -> dict[str, list[str]]:
        pred: dict[str, list[str]] = {nid: [] for nid in self.nodes}
        for edge in self.edges:
            pred[edge.target].append(edge.source)
        return pred

    def successors(self) -> dict[str, list[str]]:
        succ: dict[str, list[str]] = {nid: [] for nid in self.nodes}
        for edge in self.edges:
            succ[edge.source].append(edge.target)
        return succ

    def in_degrees(self) -> dict[str, int]:
        deg = {nid: 0 for nid in self.nodes}
        for edge in self.edges:
            deg[edge.target] += 1
        return deg
