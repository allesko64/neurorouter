from __future__ import annotations

import copy
from pathlib import Path

import pytest
import yaml

from app.estimator.signals import Signals
from app.planner import plan, route_only, route_only_timed
from app.planner.policy import load_policy
from app.planner.routes import ROUTE_LARGE, ROUTE_MEDIUM, ROUTE_SMALL


def _signals(
    *,
    difficulty: float,
    risk: int = 0,
    domain: str = "general",
    length: int = 20,
    sensitive_data: int = 0,
    error: str | None = None,
) -> Signals:
    return Signals(
        difficulty=float(difficulty),
        domain=domain,
        risk=int(risk),
        length=int(length),
        sensitive_data=int(sensitive_data),
        top_features=[{"name": "difficulty", "contribution": float(difficulty)}],
        error=error,
    )


@pytest.fixture(scope="module")
def warm_estimator():
    from app.estimator import estimate, load_estimator

    load_estimator()
    estimate("warm up embeddings for planner tests")
    return estimate


def test_t5_1_easy_request_route_1(warm_estimator):
    decision = route_only("What is the capital of France?", budget=1.0)
    assert decision.route == ROUTE_SMALL
    assert decision.rule in {"default", "medium"}
    assert decision.signals is not None
    assert decision.signals.difficulty < 0.25


def test_t5_2_medium_request_route_2():
    decision = plan(_signals(difficulty=0.30), compute_budget=1.0)
    assert decision.route == ROUTE_MEDIUM
    assert decision.rule == "medium"


def test_t5_3_medical_dosage_route_3(warm_estimator):
    decision = route_only(
        "What is the dosage of amoxicillin for a child with strep throat?",
        budget=1.0,
    )
    assert decision.route == ROUTE_LARGE
    assert decision.rule == "risk"
    assert decision.signals is not None
    assert decision.signals.risk == 1


def test_t5_4_budget_makes_medium_cheaper():
    signals = _signals(difficulty=0.30)
    rich = plan(signals, compute_budget=1.0)
    poor = plan(signals, compute_budget=0.1)
    assert rich.route == ROUTE_MEDIUM
    assert poor.route < rich.route
    assert poor.route == ROUTE_SMALL


def test_t5_5_budget_zero_risk_still_route_3():
    decision = plan(_signals(difficulty=0.01, risk=1), compute_budget=0.0)
    assert decision.route == ROUTE_LARGE
    assert decision.rule == "risk"


def test_t5_6_human_readable_reason():
    decision = plan(_signals(difficulty=0.30), compute_budget=1.0)
    assert isinstance(decision.reason, str)
    assert decision.reason.strip()
    assert "matched rule" in decision.reason
    assert decision.rule in decision.reason


def test_t5_7_risk_beats_everything():
    decision = plan(_signals(difficulty=0.01, risk=1), compute_budget=0.0)
    assert decision.route == ROUTE_LARGE
    assert decision.rule == "risk"
    assert decision.nodes
    assert any(n["id"] == "compare" for n in decision.nodes)


def test_t5_8_yaml_change_without_code_edit(tmp_path: Path):
    src = Path(__file__).resolve().parents[1] / "config" / "policy.yaml"
    raw = yaml.safe_load(src.read_text(encoding="utf-8"))
    raw = copy.deepcopy(raw)

    for rule in raw["rules"]:
        if rule["name"] == "medium":
            rule["route"] = 3
            rule["priority"] = 80

    path = tmp_path / "policy.yaml"
    path.write_text(yaml.dump(raw), encoding="utf-8")

    baseline = plan(_signals(difficulty=0.30), compute_budget=1.0)
    assert baseline.route == ROUTE_MEDIUM

    changed = plan(
        _signals(difficulty=0.30),
        compute_budget=1.0,
        policy_path=path,
    )
    assert changed.route == ROUTE_LARGE
    assert changed.rule == "medium"
    assert changed.route != baseline.route


def test_t5_9_broken_classifier_fail_safe():
    def boom(_prompt: str):
        raise RuntimeError("classifier exploded")

    decision = route_only("What is 2 + 2?", budget=0.0, estimate_fn=boom)
    assert decision.route == ROUTE_LARGE
    assert decision.fail_safe is True
    assert decision.rule == "fail_safe"
    assert "classifier exploded" in decision.reason


def test_t5_10_uncertain_band_routes_up():
    decision = plan(_signals(difficulty=0.50), compute_budget=1.0)
    assert decision.rule == "uncertain"
    assert decision.route == ROUTE_LARGE


def test_t5_11_route_only_no_model_calls_and_fast(warm_estimator, monkeypatch):
    calls: list[object] = []

    def forbidden(*_args, **_kwargs):
        calls.append(1)
        raise AssertionError("call_model must not be invoked by route_only")

    monkeypatch.setattr("app.models.wrapper.call_model", forbidden)

    route_only("warm path", budget=1.0)
    times = []
    for _ in range(5):
        _decision, ms = route_only_timed("What is 2 + 2?", budget=1.0)
        times.append(ms)

    assert calls == []
    avg = sum(times) / len(times)
    assert avg < 100.0, f"avg {avg:.1f}ms times={times}"


def test_plan_graph_has_nodes_and_edges():
    medium = plan(_signals(difficulty=0.30), compute_budget=1.0)
    assert medium.nodes
    assert medium.edges
    assert {e["source"] for e in medium.edges} <= {n["id"] for n in medium.nodes}

    large = plan(_signals(difficulty=0.90), compute_budget=1.0)
    assert large.route == ROUTE_LARGE
    assert any(n["type"] == "verifier" for n in large.nodes)


def test_load_default_policy():
    policy = load_policy()
    names = [r.name for r in policy.sorted_rules()]
    assert names[0] == "risk"
    assert "default" in names
