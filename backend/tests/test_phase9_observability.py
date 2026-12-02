from __future__ import annotations

import pytest

from app.confidence import SampledAnswer
from app.estimator.signals import Signals
from app.logging import (
    RequestStore,
    compute_metrics,
    log_failure,
    make_record,
    percentile,
    run_and_log,
    set_store,
)
from app.planner import plan
from app.planner.routes import ROUTE_SMALL


class FastProvider:
    async def sample(self, prompt, *, route, sample_index=0, query_id=None):
        return SampledAnswer(
            text="Paris",
            cost_usd=0.01,
            latency_ms=12.0,
            tokens_in=5,
            tokens_out=2,
            tier="small" if route <= 1 else "large",
        )

    async def verify_score(self, prompt, answer, *, query_id=None, route=None):
        return 0.95, "looks right", True


def _easy_signals(text: str) -> Signals:
    return Signals(
        difficulty=0.02,
        domain="general",
        risk=0,
        length=len(text),
        sensitive_data=0,
        top_features=[
            {"name": "length", "contribution": 0.1},
            {"name": "has_question", "contribution": 0.05},
        ],
    )


@pytest.fixture()
def store(tmp_path):
    path = tmp_path / "requests.sqlite3"
    s = RequestStore(path)
    set_store(s)
    yield s
    set_store(None)
    s.close()


@pytest.mark.asyncio
async def test_t9_1_twenty_requests_twenty_rows(store):
    provider = FastProvider()
    for i in range(20):
        text = f"What is the capital of France? #{i}"
        decision = plan(_easy_signals(text), compute_budget=1.0)
        await run_and_log(
            text,
            store=store,
            provider=provider,
            decision=decision,
            overhead_ms=3.0 + i * 0.1,
            threshold=0.55,
        )
    assert store.count() == 20


def test_t9_2_p95_matches_manual(store):
    values = [10, 20, 30, 40, 50, 60, 70, 80, 90, 100]
    for i, lat in enumerate(values):
        store.insert(
            make_record(
                text=f"q{i}",
                reason=f"matched rule 'default'; latency={lat}",
                latency_ms=float(lat),
                overhead_ms=1.0,
                route_chosen=1,
                cost_usd=0.01,
            )
        )
    metrics = compute_metrics(store)
    manual = percentile(values, 95)
    assert metrics.p95_latency_ms == pytest.approx(manual)
    assert metrics.p95_latency_ms == pytest.approx(95.5)


@pytest.mark.asyncio
async def test_t9_3_every_row_has_reason(store):
    provider = FastProvider()
    for i in range(5):
        text = f"Capital of Japan? {i}"
        decision = plan(_easy_signals(text), compute_budget=1.0)
        await run_and_log(
            text,
            store=store,
            provider=provider,
            decision=decision,
            overhead_ms=2.0,
        )
    rows = store.list_all()
    assert rows
    assert all(r.reason and r.reason.strip() for r in rows)
    assert all("matched rule" in r.reason or "top features" in r.reason for r in rows)


@pytest.mark.asyncio
async def test_t9_4_failed_request_still_logged(store):
    class BoomProvider:
        async def sample(self, *args, **kwargs):
            raise RuntimeError("model down")

        async def verify_score(self, *args, **kwargs):
            raise RuntimeError("model down")

    text = "This will fail"
    decision = plan(_easy_signals(text), compute_budget=1.0)
    run, record = await run_and_log(
        text,
        store=store,
        provider=BoomProvider(),
        decision=decision,
        overhead_ms=4.0,
    )
    assert run is None
    assert store.count() == 1
    assert record.error
    assert "model down" in record.error
    assert record.reason.strip()


def test_t9_4_log_failure_direct(store):
    rec = log_failure(
        "bad prompt",
        "boom",
        store=store,
        overhead_ms=1.5,
        decision=plan(_easy_signals("bad prompt"), compute_budget=1.0),
    )
    assert rec.error == "boom"
    assert store.count() == 1


@pytest.mark.asyncio
async def test_t9_5_overhead_p99_reported(store):
    provider = FastProvider()

    def fast_estimate(text: str) -> Signals:
        return _easy_signals(text)

    for i in range(25):
        await run_and_log(
            f"Easy fact {i}: capital of France?",
            store=store,
            provider=provider,
            estimate_fn=fast_estimate,
            threshold=0.55,
        )

    metrics = compute_metrics(store)
    assert metrics.n == 25
    assert metrics.p50_overhead_ms >= 0.0
    assert metrics.p99_overhead_ms >= 0.0
    assert metrics.p99_overhead_ms < 100.0
    assert metrics.mean_cost > 0.0
    assert "1" in metrics.route_share or str(ROUTE_SMALL) in metrics.route_share
