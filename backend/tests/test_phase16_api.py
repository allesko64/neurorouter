"""Phase 16.2 — public NeuroRoute API."""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

import pytest

from app.confidence import SampledAnswer
from app.estimator.signals import Signals
from app.planner import plan

BACKEND = Path(__file__).resolve().parents[1]
CONFIG = BACKEND / "config" / "neuroroute.yaml"


def _purge(*prefixes: str) -> None:
    doomed = [
        name
        for name in list(sys.modules)
        if name in prefixes or any(name.startswith(p + ".") for p in prefixes)
    ]
    for name in doomed:
        del sys.modules[name]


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


def test_t16_2_import_surface_does_not_load_fastapi():
    _purge("neuroroute", "fastapi")
    import neuroroute
    from neuroroute import NeuroRoute, RouteResult

    assert neuroroute.__version__
    assert NeuroRoute is not None
    assert RouteResult is not None
    assert "fastapi" not in sys.modules


def test_t16_2_from_config_and_arun_fields(monkeypatch):
    def fake_route_only(text, budget=1.0, **kwargs):
        return plan(_easy_signals(text), compute_budget=float(budget))

    monkeypatch.setattr("app.planner.planner.route_only", fake_route_only)
    monkeypatch.setattr("app.confidence.loop.route_only", fake_route_only)

    from neuroroute import NeuroRoute

    router = NeuroRoute.from_config(CONFIG)
    result = asyncio.run(
        router.arun("Capital of France?", budget=1.0, provider=FastProvider())
    )

    assert result.answer == "Paris"
    assert result.route in (1, 2, 3)
    assert isinstance(result.cost, float)
    assert isinstance(result.latency_ms, float)
    assert isinstance(result.confidence, float)
    assert result.reason
    assert result.escalations >= 0


def test_t16_2_sync_run_wrapper(monkeypatch):
    def fake_route_only(text, budget=1.0, **kwargs):
        return plan(_easy_signals(text), compute_budget=float(budget))

    monkeypatch.setattr("app.planner.planner.route_only", fake_route_only)
    monkeypatch.setattr("app.confidence.loop.route_only", fake_route_only)

    from neuroroute import NeuroRoute

    router = NeuroRoute.from_config(CONFIG)
    result = router.run(
        "Capital of France?", budget=0.8, provider=FastProvider()
    )
    assert result.answer == "Paris"
    assert 0.0 <= result.confidence <= 1.0


def test_t16_2_rejects_blank_prompt(monkeypatch):
    from neuroroute import NeuroRoute

    router = NeuroRoute.from_config(CONFIG)
    with pytest.raises(ValueError):
        asyncio.run(router.arun("   ", provider=FastProvider()))
