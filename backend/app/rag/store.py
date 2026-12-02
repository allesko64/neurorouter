from __future__ import annotations

import json
import os
import ssl
from abc import ABC, abstractmethod
from typing import Any, Sequence
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

import numpy as np

from app.estimator.embeddings import embed_one, embed_texts
from app.rag.types import Passage

EMBED_DIM = 384
DEFAULT_TABLE = "rag_passages"


def _asyncpg_dsn(dsn: str) -> str:
    parsed = urlparse(dsn)
    query = dict(parse_qsl(parsed.query, keep_blank_values=True))
    for key in ("sslmode", "channel_binding"):
        query.pop(key, None)
    return urlunparse(parsed._replace(query=urlencode(query)))


class VectorStore(ABC):
    @abstractmethod
    async def upsert(self, passages: Sequence[dict[str, Any]]) -> int: ...

    @abstractmethod
    async def search(self, query: str, *, top_k: int = 3) -> list[Passage]: ...

    @abstractmethod
    async def count(self) -> int: ...

    @abstractmethod
    async def clear(self) -> None: ...

    async def close(self) -> None:
        return None


class InMemoryVectorStore(VectorStore):
    def __init__(self) -> None:
        self._ids: list[str] = []
        self._texts: list[str] = []
        self._titles: list[str | None] = []
        self._metas: list[dict[str, Any]] = []
        self._vectors: np.ndarray | None = None

    async def upsert(self, passages: Sequence[dict[str, Any]]) -> int:
        if not passages:
            return 0
        texts = [str(p["text"]) for p in passages]
        vectors = embed_texts(texts)
        by_id = {pid: i for i, pid in enumerate(self._ids)}
        for p, vec in zip(passages, vectors):
            pid = str(p["id"])
            title = p.get("title")
            meta = dict(p.get("metadata") or {})
            for key in ("source_id", "chunk_index", "topic"):
                if key in p and key not in meta:
                    meta[key] = p[key]
            if pid in by_id:
                idx = by_id[pid]
                self._texts[idx] = str(p["text"])
                self._titles[idx] = str(title) if title is not None else None
                self._metas[idx] = meta
                assert self._vectors is not None
                self._vectors[idx] = vec
            else:
                self._ids.append(pid)
                self._texts.append(str(p["text"]))
                self._titles.append(str(title) if title is not None else None)
                self._metas.append(meta)
                if self._vectors is None:
                    self._vectors = np.asarray([vec], dtype=np.float64)
                else:
                    self._vectors = np.vstack([self._vectors, vec])
        return len(passages)

    async def search(self, query: str, *, top_k: int = 3) -> list[Passage]:
        if not self._ids or self._vectors is None:
            return []
        q = embed_one(query)
        scores = self._vectors @ q
        k = min(int(top_k), len(self._ids))
        idxs = np.argsort(-scores)[:k]
        out: list[Passage] = []
        for i in idxs:
            i = int(i)
            out.append(
                Passage(
                    id=self._ids[i],
                    text=self._texts[i],
                    title=self._titles[i],
                    score=float(scores[i]),
                    metadata=dict(self._metas[i]),
                )
            )
        return out

    async def count(self) -> int:
        return len(self._ids)

    async def clear(self) -> None:
        self._ids.clear()
        self._texts.clear()
        self._titles.clear()
        self._metas.clear()
        self._vectors = None


class PgVectorStore(VectorStore):
    def __init__(
        self,
        dsn: str,
        *,
        table: str = DEFAULT_TABLE,
        pool: Any | None = None,
    ) -> None:
        self.dsn = dsn
        self.table = table
        self._pool = pool
        self._owns_pool = pool is None

    async def _ensure_pool(self) -> Any:
        if self._pool is not None:
            return self._pool
        import asyncpg
        from pgvector.asyncpg import register_vector

        async def _init(conn: Any) -> None:
            await conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
            await register_vector(conn)

        self._pool = await asyncpg.create_pool(
            dsn=_asyncpg_dsn(self.dsn),
            min_size=1,
            max_size=5,
            ssl=ssl.create_default_context(),
            init=_init,
        )
        async with self._pool.acquire() as conn:
            await conn.execute(
                f"""
                CREATE TABLE IF NOT EXISTS {self.table} (
                    id TEXT PRIMARY KEY,
                    title TEXT,
                    text TEXT NOT NULL,
                    metadata JSONB NOT NULL DEFAULT '{{}}'::jsonb,
                    embedding vector({EMBED_DIM}) NOT NULL
                )
                """
            )
            await conn.execute(
                f"""
                CREATE INDEX IF NOT EXISTS {self.table}_embedding_cosine_idx
                ON {self.table}
                USING hnsw (embedding vector_cosine_ops)
                """
            )
        return self._pool

    async def upsert(self, passages: Sequence[dict[str, Any]]) -> int:
        if not passages:
            return 0
        from pgvector import Vector

        pool = await self._ensure_pool()
        texts = [str(p["text"]) for p in passages]
        vectors = embed_texts(texts)
        rows = []
        for p, vec in zip(passages, vectors):
            meta = dict(p.get("metadata") or {})
            for key in ("source_id", "chunk_index", "topic"):
                if key in p and key not in meta:
                    meta[key] = p[key]
            rows.append(
                (
                    str(p["id"]),
                    (str(p["title"]) if p.get("title") is not None else None),
                    str(p["text"]),
                    json.dumps(meta),
                    Vector(vec.tolist()),
                )
            )
        async with pool.acquire() as conn:
            await conn.executemany(
                f"""
                INSERT INTO {self.table} (id, title, text, metadata, embedding)
                VALUES ($1, $2, $3, $4::jsonb, $5)
                ON CONFLICT (id) DO UPDATE SET
                    title = EXCLUDED.title,
                    text = EXCLUDED.text,
                    metadata = EXCLUDED.metadata,
                    embedding = EXCLUDED.embedding
                """,
                rows,
            )
        return len(rows)

    async def search(self, query: str, *, top_k: int = 3) -> list[Passage]:
        from pgvector import Vector

        pool = await self._ensure_pool()
        q = Vector(embed_one(query).tolist())
        async with pool.acquire() as conn:
            rows = await conn.fetch(
                f"""
                SELECT id, title, text, metadata,
                       1 - (embedding <=> $1) AS score
                FROM {self.table}
                ORDER BY embedding <=> $1
                LIMIT $2
                """,
                q,
                int(top_k),
            )
        out: list[Passage] = []
        for row in rows:
            meta = row["metadata"]
            if isinstance(meta, str):
                meta = json.loads(meta or "{}")
            if not isinstance(meta, dict):
                meta = dict(meta or {})
            out.append(
                Passage(
                    id=str(row["id"]),
                    text=str(row["text"]),
                    title=row["title"],
                    score=float(row["score"]) if row["score"] is not None else None,
                    metadata=meta,
                )
            )
        return out

    async def count(self) -> int:
        pool = await self._ensure_pool()
        async with pool.acquire() as conn:
            val = await conn.fetchval(f"SELECT COUNT(*) FROM {self.table}")
        return int(val or 0)

    async def clear(self) -> None:
        pool = await self._ensure_pool()
        async with pool.acquire() as conn:
            await conn.execute(f"TRUNCATE TABLE {self.table}")

    async def close(self) -> None:
        if self._pool is not None and self._owns_pool:
            await self._pool.close()
            self._pool = None


_STORE: VectorStore | None = None


def database_url() -> str | None:
    return os.getenv("DATABASE_URL") or os.getenv("NEON_DATABASE_URL")


def make_store(backend: str | None = None, *, dsn: str | None = None) -> VectorStore:
    choice = (backend or os.getenv("RAG_BACKEND") or "").strip().lower()
    url = dsn or database_url()
    if choice in {"memory", "mem", "inmemory"}:
        return InMemoryVectorStore()
    if choice in {"pgvector", "postgres", "neon"} or (not choice and url):
        if not url:
            raise RuntimeError("DATABASE_URL / NEON_DATABASE_URL is required for pgvector")
        return PgVectorStore(url)
    return InMemoryVectorStore()


def get_store(*, reload: bool = False) -> VectorStore:
    global _STORE
    if _STORE is None or reload:
        _STORE = make_store()
    return _STORE


def set_store(store: VectorStore | None) -> None:
    global _STORE
    _STORE = store
