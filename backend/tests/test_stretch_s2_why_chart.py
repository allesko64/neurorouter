"""Stretch S2 — why-this-route feature contribution chart matches the log."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.api.deps import set_answer_provider
from app.api.main import create_app
from app.api.service import _route_payload
from app.estimator.signals import Signals
from app.logging import set_store
from app.logging.store import RequestStore
from app.planner.planner import plan


class FastProvider:
    async def answer(self, *args, **kwargs):
        return "Paris", 0.001, 12.0, "mock/small"

    async def sample_small(self, *args, **kwargs):
        return ["Paris"], 0.001, 8.0

    async def verify(self, *args, **kwargs):
        return 0.95, "looks right", True


def _signals_with_contribs(text: str) -> Signals:
    return Signals(
        difficulty=0.02,
        domain="general",
        risk=0,
        length=len(text),
        sensitive_data=0,
        top_features=[
            {"name": "length_norm", "value": 0.08, "contribution": -0.12},
            {"name": "qtype_what", "value": 1.0, "contribution": -0.18},
            {"name": "embedding", "value": 1.0, "contribution": -0.09},
            {"name": "has_math", "value": 0.0, "contribution": 0.01},
            {"name": "is_wh_question", "value": 1.0, "contribution": -0.04},
        ],
    )


@pytest.fixture()
def api_env(tmp_path, monkeypatch):
    db = tmp_path / "requests.sqlite3"
    monkeypatch.setenv("NEUROROUTE_DB", str(db))
    monkeypatch.setenv("CORS_ORIGINS", "http://localhost:3000")
    monkeypatch.setenv("NEUROROUTE_BANDIT_ENABLED", "false")

    def fake_route_only(text, budget=1.0, **kwargs):
        return plan(_signals_with_contribs(text), compute_budget=float(budget))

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


def test_s2_chart_matches_log_numbers(api_env):
    """Chart payload top_features equals the request log row exactly."""
    client, store = api_env
    routed = client.post(
        "/route",
        json={"text": "What is the capital of France?", "budget": 1.0},
    )
    assert routed.status_code == 200
    body = routed.json()

    assert "top_features" in body
    assert isinstance(body["top_features"], list)
    assert len(body["top_features"]) >= 3

    record = store.get(body["request_id"])
    assert record is not None
    # Chart source of truth = request log (same objects / numbers).
    assert record.top_features == body["top_features"]

    by_name = {f["name"]: float(f["contribution"]) for f in body["top_features"]}
    assert by_name["qtype_what"] == pytest.approx(-0.18)
    assert by_name["length_norm"] == pytest.approx(-0.12)
    assert by_name["embedding"] == pytest.approx(-0.09)


def test_s2_payload_helper_falls_back_to_decision_signals(tmp_path):
    from app.logging.store import make_record

    decision = plan(
        _signals_with_contribs("hello"),
        compute_budget=1.0,
    )
    record = make_record(
        text="hello",
        reason=decision.reason,
        route_chosen=decision.route,
        rule=decision.rule,
        top_features=[],  # empty log — should fall back to decision.signals
    )
    payload = _route_payload(run=None, record=record, decision=decision)
    assert payload["top_features"] == decision.signals.top_features
