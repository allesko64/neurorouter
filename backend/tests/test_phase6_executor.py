from __future__ import annotations

import asyncio
import time

import pytest

from app.executor import (
    EVENT_FAILED,
    EVENT_FINISHED,
    EVENT_STARTED,
    ExecutionGraph,
    HandlerResult,
    NodeSpec,
    execute,
    execute_parts,
    safe_calculate,
)
from app.planner.routes import build_graph


async def _sleep_handler(delay: float, cost: float = 0.01, text: str = "ok"):
    async def handler(ctx, node):
        await asyncio.sleep(delay)
        return HandlerResult(output={"text": text}, cost_usd=cost, detail=f"slept {delay}")

    return handler


@pytest.mark.asyncio
async def test_t6_1_linear_graph_runs_in_order():
    order: list[str] = []

    async def a_handler(ctx, node):
        order.append("a")
        await asyncio.sleep(0.02)
        return HandlerResult(output={"text": "A"}, cost_usd=0.1)

    async def b_handler(ctx, node):
        order.append("b")
        assert ctx.upstream["a"]["text"] == "A"
        return HandlerResult(output={"text": "B"}, cost_usd=0.2)

    record = await execute_parts(
        [
            {"id": "a", "type": "small_model"},
            {"id": "b", "type": "verifier"},
        ],
        [{"source": "a", "target": "b"}],
        prompt="linear",
        handlers_by_id={"a": a_handler, "b": b_handler},
        default_timeout_s=5.0,
    )

    assert order == ["a", "b"]
    assert record.nodes["a"].status == "ok"
    assert record.nodes["b"].status == "ok"
    assert record.answer == "B"


@pytest.mark.asyncio
async def test_t6_2_independent_nodes_run_in_parallel():
    record = await execute_parts(
        [
            {"id": "left", "type": "large_model"},
            {"id": "right", "type": "large_model"},
        ],
        [],
        prompt="parallel",
        handlers_by_id={
            "left": await _sleep_handler(0.20, cost=0.1, text="L"),
            "right": await _sleep_handler(0.20, cost=0.2, text="R"),
        },
        default_timeout_s=5.0,
    )

    assert record.nodes["left"].status == "ok"
    assert record.nodes["right"].status == "ok"
    assert record.total_latency_ms < 350
    assert record.total_latency_ms >= 180


@pytest.mark.asyncio
async def test_t6_3_timeout_is_failed_not_crash():
    async def slow(ctx, node):
        await asyncio.sleep(1.0)
        return HandlerResult(output={"text": "late"}, cost_usd=1.0)

    async def after(ctx, node):
        return HandlerResult(output={"text": "should-skip"}, cost_usd=0.5)

    record = await execute_parts(
        [
            {"id": "slow", "type": "small_model", "timeout_s": 0.05},
            {"id": "after", "type": "verifier"},
        ],
        [{"source": "slow", "target": "after"}],
        prompt="timeout",
        handlers_by_id={"slow": slow, "after": after},
        default_timeout_s=5.0,
    )

    assert record.nodes["slow"].status == "failed"
    assert "timeout" in (record.nodes["slow"].error or "")
    assert record.nodes["after"].status == "skipped"
    assert record.error is not None


@pytest.mark.asyncio
async def test_t6_4_events_arrive_in_order():
    record = await execute_parts(
        [
            {"id": "a", "type": "small_model"},
            {"id": "b", "type": "medium_model"},
        ],
        [{"source": "a", "target": "b"}],
        prompt="events",
        handlers_by_id={
            "a": await _sleep_handler(0.01, cost=0.1, text="A"),
            "b": await _sleep_handler(0.01, cost=0.2, text="B"),
        },
        default_timeout_s=5.0,
    )

    events = [(e.node_id, e.event) for e in record.events]
    assert events == [
        ("a", EVENT_STARTED),
        ("a", EVENT_FINISHED),
        ("b", EVENT_STARTED),
        ("b", EVENT_FINISHED),
    ]
    ts = [e.ts_ms for e in record.events]
    assert ts == sorted(ts)


@pytest.mark.asyncio
async def test_t6_5_run_record_totals_equal_sum_of_node_costs():
    record = await execute_parts(
        [
            {"id": "a", "type": "small_model"},
            {"id": "b", "type": "large_model"},
            {"id": "c", "type": "verifier"},
        ],
        [
            {"source": "a", "target": "c"},
            {"source": "b", "target": "c"},
        ],
        prompt="costs",
        handlers_by_id={
            "a": await _sleep_handler(0.01, cost=0.10, text="A"),
            "b": await _sleep_handler(0.01, cost=0.25, text="B"),
            "c": await _sleep_handler(0.01, cost=0.05, text="C"),
        },
        default_timeout_s=5.0,
    )

    node_sum = sum(n.cost_usd for n in record.nodes.values())
    assert record.total_cost_usd == pytest.approx(node_sum)
    assert record.total_cost_usd == pytest.approx(0.40)


@pytest.mark.asyncio
async def test_planner_route_graphs_execute():
    async def fake_model(ctx, node):
        return HandlerResult(
            output={"text": f"answer-from-{node.id}"},
            cost_usd=0.01,
        )

    async def fake_retrieve(ctx, node):
        return HandlerResult(output={"passages": ["p1"], "texts": ["p1"]}, cost_usd=0.0)

    for route, risk in ((1, 0), (2, 0), (3, 0), (3, 1)):
        g = build_graph(route, risk=risk)
        handlers_by_id = {
            n.id: (fake_retrieve if n.type == "retrieve" else fake_model)
            for n in g.nodes
        }
        record = await execute(
            ExecutionGraph.from_parts(
                [n.to_dict() for n in g.nodes],
                [e.to_dict() for e in g.edges],
                route=g.route,
            ),
            prompt="route check",
            handlers_by_id=handlers_by_id,
            default_timeout_s=5.0,
        )
        assert all(n.status == "ok" for n in record.nodes.values())
        assert record.answer


def test_safe_calculate():
    assert safe_calculate("2 + 3 * 4") == 14
    assert safe_calculate("(10 - 2) / 4") == 2


@pytest.mark.asyncio
async def test_tool_calculator_node():
    record = await execute_parts(
        [{"id": "calc", "type": "tool", "params": {"expression": "6 * 7"}}],
        [],
        prompt="ignored",
        default_timeout_s=5.0,
    )
    assert record.nodes["calc"].status == "ok"
    assert record.nodes["calc"].output["value"] == 42
    assert record.answer == "42"


@pytest.mark.asyncio
async def test_failed_node_emits_failed_event():
    async def boom(ctx, node):
        raise RuntimeError("nope")

    record = await execute_parts(
        [{"id": "x", "type": "small_model"}],
        [],
        prompt="boom",
        handlers_by_id={"x": boom},
        default_timeout_s=5.0,
    )
    assert record.nodes["x"].status == "failed"
    kinds = [e.event for e in record.events if e.node_id == "x"]
    assert kinds == [EVENT_STARTED, EVENT_FAILED]
