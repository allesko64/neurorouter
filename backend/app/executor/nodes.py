from __future__ import annotations

import ast
import operator
import re
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Protocol

from app.executor.graph import NodeSpec


@dataclass
class HandlerResult:
    output: Any
    cost_usd: float = 0.0
    detail: str | None = None


@dataclass
class ExecutionContext:
    prompt: str
    upstream: dict[str, Any] = field(default_factory=dict)
    extras: dict[str, Any] = field(default_factory=dict)
    call_model: Callable[..., Awaitable[Any]] | None = None


class NodeHandler(Protocol):
    async def __call__(self, ctx: ExecutionContext, node: NodeSpec) -> HandlerResult: ...


_TIER_FOR_TYPE = {
    "small_model": "small",
    "medium_model": "medium",
    "large_model": "large",
    "verifier": "verifier",
}

_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
    ast.USub: operator.neg,
    ast.UAdd: operator.pos,
}


def _eval_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Expression):
        return _eval_ast(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS:
        return float(_OPS[type(node.op)](_eval_ast(node.operand)))
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        return float(_OPS[type(node.op)](_eval_ast(node.left), _eval_ast(node.right)))
    raise ValueError("unsupported expression")


def safe_calculate(expression: str) -> float:
    tree = ast.parse(expression.strip(), mode="eval")
    return _eval_ast(tree)


def _extract_expression(text: str) -> str | None:
    patterns = [
        r"(?i)calculate\s+(.+)$",
        r"(?i)what\s+is\s+([0-9\.\s\+\-\*\/\(\)]+)\??\s*$",
        r"([0-9\.\s\+\-\*\/\(\)]+)",
    ]
    for pat in patterns:
        m = re.search(pat, text.strip())
        if m:
            expr = m.group(1).strip()
            if re.fullmatch(r"[0-9\.\s\+\-\*\/\(\)]+", expr):
                return expr
    return None


def _upstream_text(ctx: ExecutionContext) -> str:
    for key in ("large_model", "medium_model", "small_model", "secondary_model"):
        val = ctx.upstream.get(key)
        if isinstance(val, dict) and val.get("text"):
            return str(val["text"])
        if isinstance(val, str) and val.strip():
            return val
    for val in ctx.upstream.values():
        if isinstance(val, dict) and val.get("text"):
            return str(val["text"])
        if isinstance(val, str) and val.strip():
            return val
    return ""


def _passages_block(ctx: ExecutionContext) -> str:
    retrieve = ctx.upstream.get("retrieve")
    if not isinstance(retrieve, dict):
        return ""
    from app.rag.retrieve import format_context

    if retrieve.get("passages"):
        return format_context(retrieve["passages"])
    texts = retrieve.get("texts") or []
    if not texts:
        return ""
    return format_context([{"id": f"src-{i}", "text": t} for i, t in enumerate(texts, 1)])


async def handle_retrieve(ctx: ExecutionContext, node: NodeSpec) -> HandlerResult:
    custom = node.params.get("passages")
    if custom is not None:
        passages = list(custom)
        sources = [
            {"id": f"custom-{i}", "title": f"custom-{i}", "snippet": str(p)[:220]}
            for i, p in enumerate(passages, 1)
        ]
        return HandlerResult(
            output={
                "passages": passages,
                "texts": [str(p) for p in passages],
                "sources": sources,
                "query": ctx.prompt,
            },
            cost_usd=0.0,
            detail=f"retrieved {len(passages)} custom passages",
        )

    if ctx.extras.get("passages") is not None:
        passages = list(ctx.extras.get("passages") or [])
        return HandlerResult(
            output={
                "passages": passages,
                "texts": [str(p) for p in passages],
                "sources": [],
                "query": ctx.prompt,
            },
            cost_usd=0.0,
            detail=f"retrieved {len(passages)} extras passages",
        )

    from app.rag.retrieve import retrieve
    from app.rag.store import get_store

    top_k = int(node.params.get("top_k") or ctx.extras.get("top_k") or 3)
    store = ctx.extras.get("store") or get_store()
    result = await retrieve(ctx.prompt, top_k=top_k, store=store)
    return HandlerResult(
        output=result.to_dict(),
        cost_usd=0.0,
        detail=f"retrieved {len(result.passages)} passages in {result.latency_ms:.1f}ms",
    )


async def handle_tool(ctx: ExecutionContext, node: NodeSpec) -> HandlerResult:
    expr = node.params.get("expression") or _extract_expression(ctx.prompt)
    if not expr:
        raise ValueError("no calculable expression found")
    value = safe_calculate(str(expr))
    text = str(int(value)) if float(value).is_integer() else str(value)
    return HandlerResult(
        output={"expression": expr, "value": value, "text": text},
        cost_usd=0.0,
        detail=f"calculated {expr} = {text}",
    )


async def _call_tier(
    ctx: ExecutionContext,
    *,
    tier: str,
    messages: list[dict[str, str]],
) -> HandlerResult:
    if ctx.call_model is None:
        from app.models.wrapper import call_model

        fn = call_model
    else:
        fn = ctx.call_model

    result = await fn(tier, messages)
    text = getattr(result, "text", None)
    if text is None and isinstance(result, dict):
        text = result.get("text", "")
    cost = float(getattr(result, "cost_usd", 0.0) if not isinstance(result, dict) else result.get("cost_usd", 0.0))
    err = getattr(result, "error", None) if not isinstance(result, dict) else result.get("error")
    if err:
        raise RuntimeError(str(err))
    payload = {
        "text": str(text or ""),
        "tier": tier,
        "model_name": getattr(result, "model_name", tier) if not isinstance(result, dict) else result.get("model_name", tier),
    }
    return HandlerResult(output=payload, cost_usd=cost, detail=f"tier={tier}")


async def handle_small_model(ctx: ExecutionContext, node: NodeSpec) -> HandlerResult:
    from app.safety.prompts import with_guardrails

    messages = with_guardrails(ctx.prompt)
    return await _call_tier(ctx, tier=_TIER_FOR_TYPE["small_model"], messages=messages)


async def handle_medium_model(ctx: ExecutionContext, node: NodeSpec) -> HandlerResult:
    from app.safety.prompts import with_guardrails

    block = _passages_block(ctx)
    content = f"{block}\n\nQuestion: {ctx.prompt}".strip() if block else ctx.prompt
    messages = with_guardrails(content)
    result = await _call_tier(ctx, tier=_TIER_FOR_TYPE["medium_model"], messages=messages)
    retrieve = ctx.upstream.get("retrieve")
    source_passages = []
    if isinstance(retrieve, dict):
        source_passages = list(retrieve.get("passages") or retrieve.get("sources") or [])
    if source_passages:
        from app.rag.sources import attach_sources

        answer = ""
        if isinstance(result.output, dict):
            answer = str(result.output.get("text") or "")
        else:
            answer = str(result.output)
        attached = attach_sources(answer, source_passages)
        out = dict(result.output) if isinstance(result.output, dict) else {"text": answer}
        out.update(attached)
        return HandlerResult(output=out, cost_usd=result.cost_usd, detail=result.detail)
    return result


async def handle_large_model(ctx: ExecutionContext, node: NodeSpec) -> HandlerResult:
    from app.safety.prompts import with_guardrails

    messages = with_guardrails(ctx.prompt)
    return await _call_tier(ctx, tier=_TIER_FOR_TYPE["large_model"], messages=messages)


async def handle_verifier(ctx: ExecutionContext, node: NodeSpec) -> HandlerResult:
    answer = _upstream_text(ctx)
    secondary = ctx.upstream.get("secondary_model")
    if isinstance(secondary, dict) and secondary.get("text"):
        content = (
            f"Question: {ctx.prompt}\n"
            f"Answer A: {answer}\n"
            f"Answer B: {secondary['text']}\n"
            "Compare the answers. Reply with JSON: "
            '{"score": 0-1, "reason": "...", "final": "..."}'
        )
    else:
        content = (
            f"Question: {ctx.prompt}\n"
            f"Answer: {answer}\n"
            "Verify correctness. Reply with JSON: "
            '{"score": 0-1, "reason": "...", "final": "..."}'
        )
    messages = [{"role": "user", "content": content}]
    result = await _call_tier(ctx, tier=_TIER_FOR_TYPE["verifier"], messages=messages)
    out = dict(result.output) if isinstance(result.output, dict) else {"text": str(result.output)}
    out["verified_answer"] = answer
    return HandlerResult(output=out, cost_usd=result.cost_usd, detail=result.detail)


DEFAULT_HANDLERS: dict[str, NodeHandler] = {
    "small_model": handle_small_model,
    "retrieve": handle_retrieve,
    "medium_model": handle_medium_model,
    "large_model": handle_large_model,
    "verifier": handle_verifier,
    "tool": handle_tool,
}


def get_handler(
    node_type: str,
    overrides: dict[str, NodeHandler] | None = None,
) -> NodeHandler:
    if overrides and node_type in overrides:
        return overrides[node_type]
    if node_type not in DEFAULT_HANDLERS:
        raise KeyError(f"unknown node type: {node_type}")
    return DEFAULT_HANDLERS[node_type]
