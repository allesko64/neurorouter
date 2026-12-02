from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable

from bench.record import load_recorded, recorded_path
from app.confidence.provider import SampledAnswer, tier_for_route
from app.planner.routes import ROUTE_MEDIUM, ROUTE_SMALL


SMALL_KEYS = ("small", "small_2", "small_3")


@dataclass
class RecordedBank:
    by_key: dict[tuple[str, str], dict[str, Any]]

    @classmethod
    def from_records(cls, records: Iterable[dict[str, Any]]) -> RecordedBank:
        by_key: dict[tuple[str, str], dict[str, Any]] = {}
        for row in records:
            qid = str(row["query_id"])
            tier = str(row["tier"])
            by_key[(qid, tier)] = row
        return cls(by_key=by_key)

    @classmethod
    def load(
        cls,
        *paths: str | Path,
    ) -> RecordedBank:
        rows: list[dict[str, Any]] = []
        files = paths or (recorded_path("tiers.jsonl"), recorded_path("extras.jsonl"))
        for path in files:
            p = Path(path)
            if p.exists():
                rows.extend(load_recorded(p))
        return cls.from_records(rows)

    def get(self, query_id: str, tier: str) -> dict[str, Any] | None:
        return self.by_key.get((query_id, tier))

    def small_samples(self, query_id: str) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for key in SMALL_KEYS:
            row = self.get(query_id, key)
            if row is not None:
                out.append(row)
        if not out:
            row = self.get(query_id, "small")
            if row is not None:
                out = [row]
        return out

    def route_record(self, query_id: str, route: int) -> dict[str, Any] | None:
        if route <= ROUTE_SMALL:
            samples = self.small_samples(query_id)
            return samples[0] if samples else None
        if route == ROUTE_MEDIUM:
            return self.get(query_id, "medium_rag") or self.get(query_id, "medium")
        return self.get(query_id, "large")

    def verifier_for(self, query_id: str, route: int) -> dict[str, Any] | None:
        tier = tier_for_route(route)
        if route == ROUTE_MEDIUM:
            return (
                self.get(query_id, "verifier_medium_rag")
                or self.get(query_id, "verifier_medium")
                or self.get(query_id, f"verifier_{tier}")
            )
        return self.get(query_id, f"verifier_{tier}")


class ReplayAnswerProvider:
    def __init__(self, bank: RecordedBank) -> None:
        self.bank = bank

    def _to_sample(self, row: dict[str, Any], *, tier: str) -> SampledAnswer:
        return SampledAnswer(
            text=str(row.get("answer") or ""),
            cost_usd=float(row.get("cost_usd") or 0.0),
            latency_ms=float(row.get("latency_ms") or 0.0),
            tokens_in=int(row.get("tokens_in") or 0),
            tokens_out=int(row.get("tokens_out") or 0),
            model_name=str(row.get("model_name") or "replay"),
            tier=tier,
            error=row.get("error"),
            score=float(row["score"]) if row.get("score") is not None else None,
            meta=dict(row),
        )

    async def sample(
        self,
        prompt: str,
        *,
        route: int,
        sample_index: int = 0,
        query_id: str | None = None,
    ) -> SampledAnswer:
        if not query_id:
            raise ValueError("replay provider requires query_id")
        if route <= ROUTE_SMALL:
            samples = self.bank.small_samples(query_id)
            if not samples:
                raise KeyError(f"no small samples for {query_id}")
            row = samples[min(sample_index, len(samples) - 1)]
            return self._to_sample(row, tier=str(row.get("tier") or "small"))
        row = self.bank.route_record(query_id, route)
        if row is None:
            raise KeyError(f"no route={route} record for {query_id}")
        return self._to_sample(row, tier=str(row.get("tier") or tier_for_route(route)))

    async def verify_score(
        self,
        prompt: str,
        answer: str,
        *,
        query_id: str | None = None,
        route: int | None = None,
    ) -> tuple[float, str, bool]:
        if not query_id:
            raise ValueError("replay provider requires query_id")
        route_i = int(route or ROUTE_SMALL)
        row = self.bank.verifier_for(query_id, route_i)
        if row is not None:
            score = row.get("score")
            if score is None:
                score = row.get("verifier_score", 0.0)
            reason = str(row.get("answer") or row.get("reason") or "recorded verifier")
            return float(score), reason, True

        rec = self.bank.route_record(query_id, route_i)
        if rec is not None and rec.get("score") is not None:
            s = float(rec["score"])
            return max(0.0, min(1.0, s)), "derived from recorded task score", True
        return 0.5, "missing verifier record", False


def index_by_query(records: Iterable[dict[str, Any]]) -> dict[str, list[dict[str, Any]]]:
    out: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in records:
        out[str(row["query_id"])].append(row)
    return out
