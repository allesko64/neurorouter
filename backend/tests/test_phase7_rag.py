from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.executor import HandlerResult, execute_parts
from app.rag import (
    InMemoryVectorStore,
    attach_sources,
    ingest_file,
    retrieve,
    set_store,
)
from app.rag.chunk import chunk_text

KB_DIR = Path(__file__).resolve().parents[1] / "data" / "kb"
PASSAGES = KB_DIR / "passages.jsonl"
EVAL = KB_DIR / "eval_questions.jsonl"


def _load_eval() -> list[dict]:
    rows = []
    with EVAL.open(encoding="utf-8") as f:
        for line in f:
            if line.strip():
                rows.append(json.loads(line))
    return rows


@pytest.fixture(scope="module")
def memory_store():
    import asyncio

    store = InMemoryVectorStore()
    n = asyncio.run(ingest_file(PASSAGES, store=store, clear=True, chunk=True))
    assert n >= 100
    set_store(store)
    yield store
    set_store(None)


@pytest.mark.asyncio
async def test_t7_1_gold_passage_in_top3(memory_store):
    eval_rows = _load_eval()
    assert len(eval_rows) >= 10
    hits = 0
    misses = []
    for row in eval_rows:
        result = await retrieve(row["question"], top_k=3, store=memory_store)
        ids = [p.id.split("::", 1)[0] for p in result.passages]
        gold = row["gold_passage_id"]
        if gold in ids:
            hits += 1
        else:
            misses.append((row["id"], gold, ids))
    assert hits >= 8, f"hits={hits}/10 misses={misses}"


@pytest.mark.asyncio
async def test_t7_2_retrieval_under_200ms(memory_store):
    await retrieve("warm up embedding path", top_k=3, store=memory_store)
    times = []
    for row in _load_eval()[:8]:
        result = await retrieve(row["question"], top_k=3, store=memory_store)
        times.append(result.latency_ms)
    avg = sum(times) / len(times)
    assert avg < 200.0, f"avg {avg:.1f}ms times={times}"
    assert max(times) < 200.0, f"max {max(times):.1f}ms"


@pytest.mark.asyncio
async def test_t7_3_rag_context_better_than_empty(memory_store):
    question = "What is the capital of Australia?"
    with_rag = await retrieve(question, top_k=3, store=memory_store)
    assert with_rag.passages
    joined = " ".join(p.text for p in with_rag.passages).lower()
    assert "canberra" in joined

    empty = await retrieve(question, top_k=3, store=InMemoryVectorStore())
    assert empty.passages == []

    async def fake_medium(ctx, node):
        from app.rag.sources import attach_sources

        retrieve_out = ctx.upstream.get("retrieve") or {}
        texts = retrieve_out.get("texts") or []
        passages = retrieve_out.get("passages") or []
        if any("Canberra" in str(t) for t in texts):
            answer = "Canberra"
        else:
            answer = "I am not sure"
        if passages:
            return HandlerResult(output=attach_sources(answer, passages), cost_usd=0.01)
        return HandlerResult(output={"text": answer}, cost_usd=0.01)

    async def real_retrieve(ctx, node):
        from app.executor.nodes import handle_retrieve

        return await handle_retrieve(ctx, node)

    with_ctx = await execute_parts(
        [
            {"id": "retrieve", "type": "retrieve"},
            {"id": "medium_model", "type": "medium_model"},
        ],
        [{"source": "retrieve", "target": "medium_model"}],
        prompt=question,
        handlers={"retrieve": real_retrieve, "medium_model": fake_medium},
        extras={"store": memory_store},
        default_timeout_s=30.0,
    )
    without = await execute_parts(
        [{"id": "medium_model", "type": "medium_model"}],
        [],
        prompt=question,
        handlers={"medium_model": fake_medium},
        default_timeout_s=30.0,
    )
    assert with_ctx.answer and "Canberra" in with_ctx.answer
    assert without.answer == "I am not sure"
    assert with_ctx.nodes["medium_model"].output.get("sources")


def test_chunk_and_sources():
    chunks = chunk_text("word " * 200, chunk_size=80, overlap=10)
    assert len(chunks) > 1
    attached = attach_sources("Paris", [{"id": "cap-france", "title": "Capital of France", "text": "Paris is..."}])
    assert "Sources:" in attached["text"]
    assert attached["sources"][0]["id"] == "cap-france"


@pytest.mark.asyncio
async def test_pgvector_optional():
    import os

    url = os.getenv("DATABASE_URL") or os.getenv("NEON_DATABASE_URL")
    if not url:
        pytest.skip("DATABASE_URL not set")
    from app.rag.store import PgVectorStore

    store = PgVectorStore(url, table="rag_passages_test")
    try:
        await store.clear()
        n = await ingest_file(PASSAGES, store=store, clear=True, chunk=False)
        assert n >= 100
        result = await retrieve("What is the capital of France?", top_k=3, store=store)
        ids = [p.id for p in result.passages]
        assert "cap-france" in ids
    finally:
        await store.close()
