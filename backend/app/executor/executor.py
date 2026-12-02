from __future__ import annotations

import asyncio
import time
from typing import Any, Awaitable, Callable, Iterable

from app.executor.events import (
    EVENT_FAILED,
    EVENT_FINISHED,
    EVENT_STARTED,
    NodeEvent,
)
from app.executor.graph import ExecutionGraph, NodeSpec
from app.executor.nodes import ExecutionContext, HandlerResult, NodeHandler, get_handler
from app.executor.record import NodeResult, RunRecord


def _now_ms(t0: float) -> float:
    return (time.perf_counter() - t0) * 1000


def _output_text(out: Any) -> str | None:
    if out is None:
        return None
    if isinstance(out, dict):
        for key in ("final", "text", "value"):
            if key in out and out[key] is not None:
                val = out[key]
                if isinstance(val, float) and val.is_integer():
                    return str(int(val))
                return str(val)
        return None
    if isinstance(out, float) and out.is_integer():
        return str(int(out))
    return str(out)


def _pick_answer(record: RunRecord) -> str | None:
    type_rank = {
        "verifier": 0,
        "tool": 1,
        "medium_model": 2,
        "large_model": 3,
        "small_model": 4,
        "retrieve": 5,
    }
    preferred_ids = ("compare", "verifier", "medium_model", "large_model", "small_model", "tool")
    for nid in preferred_ids:
        node = record.nodes.get(nid)
        if node is None or node.status != "ok":
            continue
        text = _output_text(node.output)
        if text:
            return text

    ranked = sorted(
        (n for n in record.nodes.values() if n.status == "ok"),
        key=lambda n: (type_rank.get(n.type, 99), n.node_id),
    )
    for node in ranked:
        text = _output_text(node.output)
        if text:
            return text
    return None


async def _run_node(
    *,
    node: NodeSpec,
    ctx: ExecutionContext,
    handler: NodeHandler,
    timeout_s: float | None,
    t0: float,
    events: list[NodeEvent],
) -> NodeResult:
    events.append(
        NodeEvent(node_id=node.id, event=EVENT_STARTED, ts_ms=_now_ms(t0))
    )
    started = time.perf_counter()
    try:
        coro = handler(ctx, node)
        if timeout_s is not None and timeout_s > 0:
            result = await asyncio.wait_for(coro, timeout=timeout_s)
        else:
            result = await coro
        if not isinstance(result, HandlerResult):
            result = HandlerResult(output=result)
        latency_ms = (time.perf_counter() - started) * 1000
        events.append(
            NodeEvent(
                node_id=node.id,
                event=EVENT_FINISHED,
                ts_ms=_now_ms(t0),
                latency_ms=latency_ms,
                cost_usd=float(result.cost_usd),
                detail=result.detail,
            )
        )
        return NodeResult(
            node_id=node.id,
            type=node.type,
            status="ok",
            output=result.output,
            cost_usd=float(result.cost_usd),
            latency_ms=latency_ms,
        )
    except asyncio.TimeoutError:
        latency_ms = (time.perf_counter() - started) * 1000
        err = f"timeout after {timeout_s}s"
        events.append(
            NodeEvent(
                node_id=node.id,
                event=EVENT_FAILED,
                ts_ms=_now_ms(t0),
                latency_ms=latency_ms,
                error=err,
            )
        )
        return NodeResult(
            node_id=node.id,
            type=node.type,
            status="failed",
            output=None,
            cost_usd=0.0,
            latency_ms=latency_ms,
            error=err,
        )
    except Exception as exc:
        latency_ms = (time.perf_counter() - started) * 1000
        err = f"{type(exc).__name__}: {exc}"
        events.append(
            NodeEvent(
                node_id=node.id,
                event=EVENT_FAILED,
                ts_ms=_now_ms(t0),
                latency_ms=latency_ms,
                error=err,
            )
        )
        return NodeResult(
            node_id=node.id,
            type=node.type,
            status="failed",
            output=None,
            cost_usd=0.0,
            latency_ms=latency_ms,
            error=err,
        )


async def execute(
    graph: ExecutionGraph,
    prompt: str,
    *,
    handlers: dict[str, NodeHandler] | None = None,
    handlers_by_id: dict[str, NodeHandler] | None = None,
    call_model: Callable[..., Awaitable[Any]] | None = None,
    extras: dict[str, Any] | None = None,
    default_timeout_s: float | None = 30.0,
) -> RunRecord:
    t0 = time.perf_counter()
    record = RunRecord(prompt=prompt, route=graph.route)
    events: list[NodeEvent] = []
    outputs: dict[str, Any] = {}
    remaining = set(graph.nodes)
    indegree = graph.in_degrees()
    succ = graph.successors()
    pred = graph.predecessors()
    blocked: set[str] = set()

    while remaining:
        ready = sorted(
            nid
            for nid in remaining
            if indegree[nid] == 0 and nid not in blocked
        )
        if not ready:
            for nid in sorted(remaining):
                node = graph.nodes[nid]
                err = "skipped: upstream failed or cycle"
                events.append(
                    NodeEvent(
                        node_id=nid,
                        event=EVENT_FAILED,
                        ts_ms=_now_ms(t0),
                        error=err,
                    )
                )
                record.nodes[nid] = NodeResult(
                    node_id=nid,
                    type=node.type,
                    status="skipped",
                    error=err,
                )
            break

        async def _one(nid: str) -> NodeResult:
            node = graph.nodes[nid]
            upstream = {
                p: outputs[p]
                for p in pred[nid]
                if p in outputs
            }
            ctx = ExecutionContext(
                prompt=prompt,
                upstream=upstream,
                extras=dict(extras or {}),
                call_model=call_model,
            )
            if handlers_by_id and nid in handlers_by_id:
                handler = handlers_by_id[nid]
            else:
                handler = get_handler(node.type, handlers)
            timeout = node.timeout_s
            if timeout is None:
                timeout = default_timeout_s
            return await _run_node(
                node=node,
                ctx=ctx,
                handler=handler,
                timeout_s=timeout,
                t0=t0,
                events=events,
            )

        results = await asyncio.gather(*[_one(nid) for nid in ready])
        for nid, result in zip(ready, results):
            remaining.discard(nid)
            record.nodes[nid] = result
            if result.status == "ok":
                outputs[nid] = result.output
                for child in succ[nid]:
                    indegree[child] -= 1
            else:
                stack = list(succ[nid])
                while stack:
                    child = stack.pop()
                    if child in blocked or child not in remaining:
                        continue
                    blocked.add(child)
                    stack.extend(succ[child])

    record.events = events
    record.recompute_totals()
    record.total_latency_ms = _now_ms(t0)
    record.answer = _pick_answer(record)
    if any(n.status == "failed" for n in record.nodes.values()):
        failed = [n.node_id for n in record.nodes.values() if n.status == "failed"]
        record.error = f"node failures: {', '.join(failed)}"
    return record


async def execute_parts(
    nodes: Iterable[dict[str, Any] | NodeSpec],
    edges: Iterable[dict[str, Any]],
    prompt: str,
    *,
    route: int | None = None,
    default_timeout_s: float | None = 30.0,
    **kwargs: Any,
) -> RunRecord:
    graph = ExecutionGraph.from_parts(
        nodes,
        edges,
        route=route,
        default_timeout_s=default_timeout_s,
    )
    return await execute(
        graph,
        prompt,
        default_timeout_s=default_timeout_s,
        **kwargs,
    )


async def execute_decision(
    decision: Any,
    prompt: str,
    **kwargs: Any,
) -> RunRecord:
    nodes = getattr(decision, "nodes", None) or decision["nodes"]
    edges = getattr(decision, "edges", None) or decision["edges"]
    route = getattr(decision, "route", None)
    if route is None and isinstance(decision, dict):
        route = decision.get("route")
    return await execute_parts(nodes, edges, prompt, route=route, **kwargs)
