"""Phase 16.4 — OpenAI-compatible neuroroute serve."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.confidence import SampledAnswer
from app.estimator.signals import Signals
from app.planner import plan
from neuroroute.model_id import extract_user_prompt, parse_model_id
from neuroroute.openai_server import create_openai_app
from neuroroute.router import NeuroRoute

BACKEND = Path(__file__).resolve().parents[1]
CONFIG = BACKEND / "config" / "neuroroute.yaml"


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
        top_features=[{"name": "length", "contribution": 0.1}],
    )


@pytest.fixture()
def patched_router(monkeypatch):
    def fake_route_only(text, budget=1.0, **kwargs):
        return plan(_easy_signals(text), compute_budget=float(budget))

    monkeypatch.setattr("app.planner.planner.route_only", fake_route_only)
    monkeypatch.setattr("app.confidence.loop.route_only", fake_route_only)

    router = NeuroRoute.from_config(CONFIG)

    async def arun(prompt, budget=None, *, provider=None, query_id=None):
        return await NeuroRoute.arun(
            router,
            prompt,
            budget,
            provider=provider or FastProvider(),
            query_id=query_id,
        )

    monkeypatch.setattr(router, "arun", arun)
    return router


def test_parse_model_id_variants():
    assert parse_model_id("neuroroute", default_budget=1.0) == ("neuroroute", 1.0)
    assert parse_model_id("neuroroute-budget-0.3")[1] == pytest.approx(0.3)
    with pytest.raises(ValueError):
        parse_model_id("gpt-4o")
    with pytest.raises(ValueError):
        parse_model_id("neuroroute-budget-2")


def test_extract_user_prompt():
    assert (
        extract_user_prompt(
            [
                {"role": "system", "content": "ignore"},
                {"role": "user", "content": "Capital of France?"},
            ]
        )
        == "Capital of France?"
    )


def test_t16_3_chat_completions_shape(patched_router):
    app = create_openai_app(router=patched_router)
    client = TestClient(app)

    health = client.get("/health")
    assert health.status_code == 200

    res = client.post(
        "/v1/chat/completions",
        json={
            "model": "neuroroute-budget-0.5",
            "messages": [{"role": "user", "content": "Capital of France?"}],
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["object"] == "chat.completion"
    assert body["choices"][0]["message"]["content"] == "Paris"
    meta = body["neuroroute"]
    assert meta["route"] in (1, 2, 3)
    assert "cost" in meta and "reason" in meta
    assert meta["budget"] == pytest.approx(0.5)


def test_import_neuroroute_still_skips_fastapi_until_serve():
    doomed = [
        n
        for n in list(sys.modules)
        if n == "fastapi"
        or n.startswith("fastapi.")
        or n == "neuroroute"
        or n.startswith("neuroroute.")
    ]
    for n in doomed:
        del sys.modules[n]
    import neuroroute

    assert neuroroute.__version__
    assert "fastapi" not in sys.modules
