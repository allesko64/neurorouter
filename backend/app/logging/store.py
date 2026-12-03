from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable, Sequence

DEFAULT_DB_PATH = Path(__file__).resolve().parents[2] / "data" / "requests.sqlite3"


@dataclass
class RequestRecord:
    id: str
    created_at: str
    text: str
    reason: str
    features: dict[str, Any] = field(default_factory=dict)
    difficulty: float | None = None
    risk: int | None = None
    route_chosen: int | None = None
    routes_visited: list[int] = field(default_factory=list)
    escalations: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    cost_usd: float = 0.0
    latency_ms: float = 0.0
    overhead_ms: float = 0.0
    confidence: float | None = None
    correct: int | None = None
    rule: str | None = None
    top_features: list[dict[str, Any]] = field(default_factory=list)
    error: str | None = None
    query_id: str | None = None
    answer: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def connect(path: str | Path | None = None) -> sqlite3.Connection:
    db_path = Path(path) if path else DEFAULT_DB_PATH
    db_path.parent.mkdir(parents=True, exist_ok=True)
    # FastAPI/TestClient may touch the store from worker threads.
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS requests (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            text TEXT NOT NULL,
            features TEXT,
            difficulty REAL,
            risk INTEGER,
            route_chosen INTEGER,
            routes_visited TEXT,
            escalations INTEGER NOT NULL DEFAULT 0,
            tokens_in INTEGER NOT NULL DEFAULT 0,
            tokens_out INTEGER NOT NULL DEFAULT 0,
            cost_usd REAL NOT NULL DEFAULT 0,
            latency_ms REAL NOT NULL DEFAULT 0,
            overhead_ms REAL NOT NULL DEFAULT 0,
            confidence REAL,
            correct INTEGER,
            reason TEXT NOT NULL,
            rule TEXT,
            top_features TEXT,
            error TEXT,
            query_id TEXT,
            answer TEXT
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_requests_created_at ON requests(created_at)"
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS feedback (
            id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            request_id TEXT NOT NULL,
            rating TEXT NOT NULL,
            note TEXT,
            FOREIGN KEY(request_id) REFERENCES requests(id)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_feedback_request_id ON feedback(request_id)"
    )
    conn.commit()


@dataclass
class FeedbackRecord:
    id: str
    created_at: str
    request_id: str
    rating: str
    note: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class RequestStore:
    def __init__(self, path: str | Path | None = None) -> None:
        self.path = Path(path) if path else DEFAULT_DB_PATH
        self._conn = connect(self.path)
        self._lock = threading.Lock()
        init_db(self._conn)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    def clear(self) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM requests")
            self._conn.commit()

    def insert(self, record: RequestRecord) -> RequestRecord:
        if not (record.reason or "").strip():
            raise ValueError("reason must be non-empty")
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO requests (
                    id, created_at, text, features, difficulty, risk, route_chosen,
                    routes_visited, escalations, tokens_in, tokens_out, cost_usd,
                    latency_ms, overhead_ms, confidence, correct, reason, rule,
                    top_features, error, query_id, answer
                ) VALUES (
                    ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                )
                """,
                (
                    record.id,
                    record.created_at,
                    record.text,
                    json.dumps(record.features or {}),
                    record.difficulty,
                    record.risk,
                    record.route_chosen,
                    json.dumps(list(record.routes_visited or [])),
                    int(record.escalations),
                    int(record.tokens_in),
                    int(record.tokens_out),
                    float(record.cost_usd),
                    float(record.latency_ms),
                    float(record.overhead_ms),
                    record.confidence,
                    record.correct,
                    record.reason,
                    record.rule,
                    json.dumps(record.top_features or []),
                    record.error,
                    record.query_id,
                    record.answer,
                ),
            )
            self._conn.commit()
        return record

    def count(self) -> int:
        with self._lock:
            row = self._conn.execute("SELECT COUNT(*) AS n FROM requests").fetchone()
            return int(row["n"])

    def list_all(self) -> list[RequestRecord]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM requests ORDER BY created_at ASC"
            ).fetchall()
            return [self._from_row(r) for r in rows]

    def get(self, request_id: str) -> RequestRecord | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM requests WHERE id = ?", (request_id,)
            ).fetchone()
            return self._from_row(row) if row else None

    def add_feedback(
        self,
        request_id: str,
        rating: str,
        *,
        note: str | None = None,
    ) -> FeedbackRecord:
        cleaned = (rating or "").strip().lower()
        if cleaned not in {"good", "bad"}:
            raise ValueError("rating must be 'good' or 'bad'")
        record = FeedbackRecord(
            id=new_request_id(),
            created_at=_utc_now(),
            request_id=request_id,
            rating=cleaned,
            note=(note or None),
        )
        with self._lock:
            exists = self._conn.execute(
                "SELECT 1 FROM requests WHERE id = ?", (request_id,)
            ).fetchone()
            if not exists:
                raise KeyError(f"unknown request_id: {request_id}")
            self._conn.execute(
                """
                INSERT INTO feedback (id, created_at, request_id, rating, note)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    record.id,
                    record.created_at,
                    record.request_id,
                    record.rating,
                    record.note,
                ),
            )
            self._conn.commit()
        return record

    def list_feedback(self, request_id: str | None = None) -> list[FeedbackRecord]:
        with self._lock:
            if request_id:
                rows = self._conn.execute(
                    "SELECT * FROM feedback WHERE request_id = ? ORDER BY created_at ASC",
                    (request_id,),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    "SELECT * FROM feedback ORDER BY created_at ASC"
                ).fetchall()
            return [
                FeedbackRecord(
                    id=r["id"],
                    created_at=r["created_at"],
                    request_id=r["request_id"],
                    rating=r["rating"],
                    note=r["note"],
                )
                for r in rows
            ]

    def latencies(self) -> list[float]:
        rows = self._conn.execute("SELECT latency_ms FROM requests").fetchall()
        return [float(r["latency_ms"]) for r in rows]

    def overheads(self) -> list[float]:
        rows = self._conn.execute("SELECT overhead_ms FROM requests").fetchall()
        return [float(r["overhead_ms"]) for r in rows]

    def costs(self) -> list[float]:
        rows = self._conn.execute("SELECT cost_usd FROM requests").fetchall()
        return [float(r["cost_usd"]) for r in rows]

    def routes(self) -> list[int | None]:
        rows = self._conn.execute("SELECT route_chosen FROM requests").fetchall()
        return [r["route_chosen"] for r in rows]

    @staticmethod
    def _from_row(row: sqlite3.Row) -> RequestRecord:
        return RequestRecord(
            id=row["id"],
            created_at=row["created_at"],
            text=row["text"],
            reason=row["reason"],
            features=json.loads(row["features"] or "{}"),
            difficulty=row["difficulty"],
            risk=row["risk"],
            route_chosen=row["route_chosen"],
            routes_visited=json.loads(row["routes_visited"] or "[]"),
            escalations=int(row["escalations"] or 0),
            tokens_in=int(row["tokens_in"] or 0),
            tokens_out=int(row["tokens_out"] or 0),
            cost_usd=float(row["cost_usd"] or 0.0),
            latency_ms=float(row["latency_ms"] or 0.0),
            overhead_ms=float(row["overhead_ms"] or 0.0),
            confidence=row["confidence"],
            correct=row["correct"],
            rule=row["rule"],
            top_features=json.loads(row["top_features"] or "[]"),
            error=row["error"],
            query_id=row["query_id"],
            answer=row["answer"],
        )


def new_request_id() -> str:
    return uuid.uuid4().hex


def make_record(
    *,
    text: str,
    reason: str,
    request_id: str | None = None,
    created_at: str | None = None,
    **kwargs: Any,
) -> RequestRecord:
    return RequestRecord(
        id=request_id or new_request_id(),
        created_at=created_at or _utc_now(),
        text=text,
        reason=reason,
        **kwargs,
    )


_STORE: RequestStore | None = None


def get_store(path: str | Path | None = None, *, reload: bool = False) -> RequestStore:
    global _STORE
    if _STORE is None or reload or path is not None:
        _STORE = RequestStore(path)
    return _STORE


def set_store(store: RequestStore | None) -> None:
    global _STORE
    _STORE = store
