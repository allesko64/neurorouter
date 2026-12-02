from __future__ import annotations

import time
from typing import Any

from app.rag.store import VectorStore, get_store
from app.rag.types import RetrievalResult


async def retrieve(
    query: str,
    *,
    top_k: int = 3,
    store: VectorStore | None = None,
) -> RetrievalResult:
    if query is None or not str(query).strip():
        raise ValueError("query is empty")
    active = store or get_store()
    t0 = time.perf_counter()
    passages = await active.search(str(query), top_k=top_k)
    latency_ms = (time.perf_counter() - t0) * 1000
    return RetrievalResult(query=str(query), passages=passages, latency_ms=latency_ms)


def format_context(passages: list[Any]) -> str:
    if not passages:
        return ""
    lines = []
    for i, p in enumerate(passages, start=1):
        if hasattr(p, "text"):
            title = getattr(p, "title", None) or getattr(p, "id", f"src-{i}")
            text = p.text
        elif isinstance(p, dict):
            title = p.get("title") or p.get("id") or f"src-{i}"
            text = p.get("text") or ""
        else:
            title = f"src-{i}"
            text = str(p)
        lines.append(f"[{i}] ({title}) {text}")
    return "Context:\n" + "\n".join(lines)
