from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


ROUTE_SMALL = 1
ROUTE_MEDIUM = 2
ROUTE_LARGE = 3

VALID_ROUTES = (ROUTE_SMALL, ROUTE_MEDIUM, ROUTE_LARGE)


@dataclass
class GraphNode:
    id: str
    type: str
    reason: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class GraphEdge:
    source: str
    target: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RouteGraph:
    route: int
    nodes: list[GraphNode] = field(default_factory=list)
    edges: list[GraphEdge] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "route": self.route,
            "nodes": [n.to_dict() for n in self.nodes],
            "edges": [e.to_dict() for e in self.edges],
        }


def bump_route(route: int, steps: int = 1) -> int:
    return min(ROUTE_LARGE, max(ROUTE_SMALL, int(route) + int(steps)))


def build_graph(route: int, *, risk: int = 0) -> RouteGraph:
    route = int(route)
    if route not in VALID_ROUTES:
        raise ValueError(f"unknown route {route}")

    if route == ROUTE_SMALL:
        return RouteGraph(
            route=ROUTE_SMALL,
            nodes=[
                GraphNode(
                    id="small_model",
                    type="small_model",
                    reason="low difficulty and low risk",
                )
            ],
            edges=[],
        )

    if route == ROUTE_MEDIUM:
        return RouteGraph(
            route=ROUTE_MEDIUM,
            nodes=[
                GraphNode(
                    id="retrieve",
                    type="retrieve",
                    reason="ground medium model with retrieved context",
                ),
                GraphNode(
                    id="medium_model",
                    type="medium_model",
                    reason="medium difficulty needs stronger model",
                ),
            ],
            edges=[GraphEdge(source="retrieve", target="medium_model")],
        )

    if risk:
        return RouteGraph(
            route=ROUTE_LARGE,
            nodes=[
                GraphNode(
                    id="large_model",
                    type="large_model",
                    reason="high-risk floor requires the large model",
                ),
                GraphNode(
                    id="secondary_model",
                    type="large_model",
                    reason="second independent answer for high-risk compare",
                ),
                GraphNode(
                    id="compare",
                    type="verifier",
                    reason="compare both answers before returning",
                ),
            ],
            edges=[
                GraphEdge(source="large_model", target="compare"),
                GraphEdge(source="secondary_model", target="compare"),
            ],
        )

    return RouteGraph(
        route=ROUTE_LARGE,
        nodes=[
            GraphNode(
                id="large_model",
                type="large_model",
                reason="high difficulty needs the large model",
            ),
            GraphNode(
                id="verifier",
                type="verifier",
                reason="second model checks the large-model answer",
            ),
        ],
        edges=[GraphEdge(source="large_model", target="verifier")],
    )
