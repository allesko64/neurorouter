from __future__ import annotations

import argparse
import asyncio
import json
from pathlib import Path
from typing import Any

from app.rag.chunk import chunk_documents
from app.rag.store import VectorStore, get_store, make_store, set_store

DEFAULT_KB = Path(__file__).resolve().parents[2] / "data" / "kb" / "passages.jsonl"


def load_passages(path: str | Path) -> list[dict[str, Any]]:
    p = Path(path)
    rows: list[dict[str, Any]] = []
    with p.open(encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rows.append(json.loads(line))
    return rows


async def ingest_passages(
    passages: list[dict[str, Any]],
    *,
    store: VectorStore | None = None,
    chunk: bool = True,
    clear: bool = False,
) -> int:
    active = store or get_store()
    if clear:
        await active.clear()
    docs = chunk_documents(passages) if chunk else passages
    return await active.upsert(docs)


async def ingest_file(
    path: str | Path = DEFAULT_KB,
    *,
    store: VectorStore | None = None,
    chunk: bool = True,
    clear: bool = False,
    backend: str | None = None,
) -> int:
    if store is None and backend is not None:
        store = make_store(backend)
        set_store(store)
    rows = load_passages(path)
    return await ingest_passages(rows, store=store, chunk=chunk, clear=clear)


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Ingest RAG passages into the vector store")
    parser.add_argument("--source", type=str, default=str(DEFAULT_KB))
    parser.add_argument("--backend", type=str, default=None, help="memory|pgvector")
    parser.add_argument("--clear", action="store_true")
    parser.add_argument("--no-chunk", action="store_true")
    args = parser.parse_args(argv)

    from dotenv import load_dotenv

    load_dotenv()
    n = asyncio.run(
        ingest_file(
            args.source,
            backend=args.backend,
            clear=args.clear,
            chunk=not args.no_chunk,
        )
    )
    print(f"ingested {n} chunks from {args.source}")


if __name__ == "__main__":
    main()
