from __future__ import annotations

import json
from concurrent.futures import ThreadPoolExecutor, as_completed

import pytest
from fastapi.testclient import TestClient

from app.api.deps import set_answer_provider
from app.api.main import create_app
from app.confidence import SampledAnswer
from app.estimator.signals import Signals
from app.logging import set_store
from app.logging.store import RequestStore
from app.planner import plan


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
def api_env(tmp_path, monkeypatch):
    db = tmp_path / "requests.sqlite3"
    monkeypatch.setenv("NEUROROUTE_DB", str(db))
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000")

    def fake_route_only(text, budget=1.0, **kwargs):
        return plan(_easy_signals(text), compute_budget=float(budget))

    monkeypatch.setattr("app.api.service.route_only", fake_route_only)
    monkeypatch.setattr("app.logging.recorder.route_only", fake_route_only)

    provider = FastProvider()
    set_answer_provider(provider)
    app = create_app(provider=provider)
    with TestClient(app) as client:
        store: RequestStore = client.app.state.store
        yield client, store
    set_answer_provider(None)
    set_store(None)


def test_t12_1_curl_each_endpoint(api_env):
    client, store = api_env

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["status"] == "ok"

    routed = client.post("/route", json={"text": "Capital of France?", "budget": 1.0})
    assert routed.status_code == 200
    body = routed.json()
    assert body["answer"]
    assert body["route"] in (1, 2, 3)
    assert "reason" in body and body["reason"]
    assert "cost" in body and "latency" in body
    assert body["request_id"]
    assert store.count() == 1

    metrics = client.get("/metrics")
    assert metrics.status_code == 200
    m = metrics.json()
    assert m["n"] == 1
    assert "mean_cost" in m
    assert "p95_latency_ms" in m

    results = client.get("/benchmark/results")
    assert results.status_code == 200
    payload = results.json()
    assert "strategies" in payload
    assert payload.get("headline") or payload.get("n")


def test_t12_2_stream_events_in_order(api_env):
    client, _store = api_env
    with client.websocket_connect("/route/stream") as ws:
        ws.send_json({"text": "Capital of France?", "budget": 1.0})
        events = []
        while True:
            msg = ws.receive_json()
            events.append(msg)
            if msg.get("type") in {"done", "error"}:
                break

    assert events, "expected stream events"
    assert events[-1]["type"] == "done"
    types = [e.get("type") for e in events]
    assert "graph" in types or "node" in types
    assert any(e.get("type") == "node" for e in events)
    done = events[-1]
    assert done.get("answer")
    assert done.get("reason")


def test_t12_2b_sse_stream_ends_with_done(api_env):
    client, _store = api_env
    with client.stream(
        "POST",
        "/route/stream",
        json={"text": "Capital of France?", "budget": 0.8},
    ) as resp:
        assert resp.status_code == 200
        chunks = []
        for line in resp.iter_lines():
            if line.startswith("data: "):
                chunks.append(json.loads(line[6:]))
    assert chunks
    assert chunks[-1]["type"] == "done"


def test_t12_3_bad_input_gives_422(api_env):
    client, store = api_env
    empty = client.post("/route", json={"text": "", "budget": 1.0})
    assert empty.status_code == 422

    blank = client.post("/route", json={"text": "   ", "budget": 1.0})
    assert blank.status_code == 422

    too_short = client.post("/route", json={"text": "a", "budget": 1.0})
    assert too_short.status_code == 422

    too_long = client.post("/route", json={"text": "x" * 4001, "budget": 1.0})
    assert too_long.status_code == 422

    control = client.post("/route", json={"text": "hello\x00world", "budget": 1.0})
    assert control.status_code == 422

    spam = client.post("/route", json={"text": "a" * 81, "budget": 1.0})
    assert spam.status_code == 422

    bad_budget = client.post("/route", json={"text": "hi", "budget": 5})
    assert bad_budget.status_code == 422

    assert store.count() == 0


def test_t12_4_five_concurrent_requests_logged(api_env):
    client, store = api_env

    def one(i: int):
        return client.post(
            "/route",
            json={"text": f"Capital of France? #{i}", "budget": 1.0},
        )

    with ThreadPoolExecutor(max_workers=5) as pool:
        futures = [pool.submit(one, i) for i in range(5)]
        responses = [f.result() for f in as_completed(futures)]

    assert all(r.status_code == 200 for r in responses)
    assert store.count() == 5
    metrics = client.get("/metrics").json()
    assert metrics["n"] == 5


def test_t12_5_docker_compose_file_exists():
    from pathlib import Path

    root = Path(__file__).resolve().parents[2]  # repo root (…/neurorouter)
    assert (root / "docker-compose.yml").exists()
    assert (root / "Dockerfile").exists()
    compose = (root / "docker-compose.yml").read_text(encoding="utf-8")
    assert "backend:" in compose
    assert "8000:8000" in compose


def test_benchmark_run_streams_progress(api_env):
    client, _store = api_env
    with client.stream(
        "POST",
        "/benchmark/run",
        json={"n": 3, "budget": 1.0, "threshold": 0.55},
    ) as resp:
        assert resp.status_code == 200
        events = []
        for line in resp.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    assert events
    assert events[0]["type"] == "progress"
    assert events[-1]["type"] == "done"
    assert events[-1]["n"] == 3
