"""Stretch S3 — learning bandit (uncertain-only, risk floor, off-switch)."""

from __future__ import annotations

from pathlib import Path

import pytest

from app.estimator.signals import Signals
from app.planner.bandit import (
    BanditConfig,
    BanditRouter,
    apply_feedback_update,
    compute_reward,
    get_bandit,
    observe_outcome,
    reset_bandit,
    set_bandit_config,
    uncertain_menu,
)
from app.planner.planner import plan
from app.planner.routes import ROUTE_LARGE, ROUTE_MEDIUM, ROUTE_SMALL


def _signals(*, difficulty: float, risk: int = 0) -> Signals:
    return Signals(
        difficulty=float(difficulty),
        domain="general",
        risk=int(risk),
        length=20,
        sensitive_data=0,
        top_features=[{"name": "difficulty", "contribution": float(difficulty)}],
    )


@pytest.fixture(autouse=True)
def _bandit_isolated(tmp_path: Path):
    set_bandit_config(
        BanditConfig(
            enabled=False,
            state_path=tmp_path / "bandit_state.json",
            cost_weight=0.5,
            cost_ref_usd=0.01,
            epsilon=0.0,
            seed=7,
        ),
        reload_state=True,
    )
    reset_bandit(seed=7)
    yield
    set_bandit_config(BanditConfig(enabled=False), reload_state=True)


def test_uncertain_menu_is_base_and_one_up():
    assert uncertain_menu(1) == [1, 2]
    assert uncertain_menu(2) == [2, 3]
    assert uncertain_menu(3) == [3]


def test_t_s3_3_bandit_off_matches_legacy_up():
    """T-S3.3 — switch off → exact old uncertain behaviour (always route up)."""
    set_bandit_config(
        BanditConfig(enabled=False, epsilon=0.0, seed=7),
        reload_state=True,
    )
    off = plan(_signals(difficulty=0.45), compute_budget=1.0)
    assert off.rule == "uncertain"
    assert off.route == ROUTE_LARGE  # base medium(2) + up
    assert off.matched_signals.get("bandit") is False

    # Even with enabled=False after enabling once, legacy path holds.
    set_bandit_config(
        BanditConfig(enabled=False, epsilon=1.0, seed=1),
        reload_state=True,
    )
    again = plan(_signals(difficulty=0.45), compute_budget=1.0)
    assert again.route == off.route
    assert again.rule == off.rule


def test_t_s3_2_risk_floor_with_bandit_on():
    """T-S3.2 — risk floor still 100% with bandit enabled."""
    set_bandit_config(
        BanditConfig(enabled=True, epsilon=1.0, seed=3),
        reload_state=True,
    )
    reset_bandit(seed=3)

    for budget in (0.0, 0.5, 1.0):
        for difficulty in (0.01, 0.45, 0.90):
            decision = plan(
                _signals(difficulty=difficulty, risk=1),
                compute_budget=budget,
            )
            assert decision.route == ROUTE_LARGE
            assert decision.rule == "risk"
            assert decision.matched_signals.get("bandit_mode") in {
                None,
                False,
                "risk_floor",
            } or decision.matched_signals.get("bandit") is False


def test_bandit_only_fires_when_uncertain():
    set_bandit_config(
        BanditConfig(enabled=True, epsilon=0.0, seed=7),
        reload_state=True,
    )
    reset_bandit(seed=7)

    easy = plan(_signals(difficulty=0.05), compute_budget=1.0)
    assert easy.rule in {"default", "medium"}
    assert easy.matched_signals.get("bandit") is False

    hard = plan(_signals(difficulty=0.90), compute_budget=1.0)
    assert hard.rule == "hard"
    assert hard.route == ROUTE_LARGE
    assert hard.matched_signals.get("bandit") is False

    unsure = plan(_signals(difficulty=0.45), compute_budget=1.0)
    assert unsure.rule == "uncertain"
    assert unsure.matched_signals.get("bandit") is True
    assert unsure.route in {ROUTE_MEDIUM, ROUTE_LARGE}


def test_bandit_learns_cheaper_arm():
    set_bandit_config(
        BanditConfig(enabled=True, epsilon=0.0, seed=7),
        reload_state=True,
    )
    router = reset_bandit(seed=7)

    # Route 2: good + cheap. Route 3: good + expensive.
    for _ in range(12):
        observe_outcome(2, quality=1.0, cost_usd=0.001, persist=False)
        observe_outcome(3, quality=1.0, cost_usd=0.02, persist=False)

    picks = [router.select([2, 3]) for _ in range(20)]
    assert picks.count(2) >= 18


def test_feedback_updates_only_uncertain_requests():
    set_bandit_config(
        BanditConfig(enabled=True, epsilon=0.0, seed=7),
        reload_state=True,
    )
    reset_bandit(seed=7)

    skipped = apply_feedback_update(
        rule="hard",
        route_chosen=3,
        cost_usd=0.01,
        rating="good",
        risk=0,
    )
    assert skipped is None
    assert get_bandit().updates == 0

    updated = apply_feedback_update(
        rule="uncertain",
        route_chosen=2,
        cost_usd=0.002,
        rating="good",
        risk=0,
    )
    assert updated is not None
    assert updated["updated"] is True
    assert get_bandit().updates == 1

    blocked = apply_feedback_update(
        rule="uncertain",
        route_chosen=2,
        cost_usd=0.002,
        rating="bad",
        risk=1,
    )
    assert blocked is None


def test_t_s3_1_cost_trends_down_while_quality_holds():
    """T-S3.1 — with a clear cheap-good arm, cost falls; quality stays high."""
    set_bandit_config(
        BanditConfig(enabled=True, epsilon=0.05, seed=11, cost_weight=0.5),
        reload_state=True,
    )
    reset_bandit(seed=11)

    costs: list[float] = []
    scores: list[float] = []
    # Synthetic world: both arms score ~1.0, but route 2 is 20× cheaper.
    arm_cost = {ROUTE_MEDIUM: 0.001, ROUTE_LARGE: 0.02}
    for _ in range(120):
        decision = plan(_signals(difficulty=0.45), compute_budget=1.0)
        assert decision.rule == "uncertain"
        route = int(decision.route)
        cost = arm_cost[route]
        score = 1.0
        observe_outcome(route, quality=score, cost_usd=cost, persist=False)
        costs.append(cost)
        scores.append(score)

    early = sum(costs[:40]) / 40
    late = sum(costs[-40:]) / 40
    assert late < early
    assert sum(scores) / len(scores) >= 0.99


def test_bandit_sim_risk_floor_and_quality_margin():
    """300-request recorded sim: risk floor holds; quality near always-up."""
    from bench.bandit_sim import run_simulation
    from bench.record import load_recorded, recorded_path

    if not recorded_path("tiers.jsonl").exists() or not load_recorded(
        recorded_path("tiers.jsonl")
    ):
        pytest.skip("recorded tiers.jsonl missing")

    on = run_simulation(n=300, enabled=True, seed=7)
    off = run_simulation(n=300, enabled=False, seed=7)
    s_on = on["summary"]
    s_off = off["summary"]

    assert s_on["risk_rows"] == s_on["risk_route3"]
    assert s_on["bandit_decisions"] > 0
    assert s_on["mean_score"] + 0.05 >= s_off["mean_score"]


def test_bandit_state_roundtrip(tmp_path: Path):
    path = tmp_path / "state.json"
    router = BanditRouter(epsilon=0.1, seed=2)
    router.update(2, 0.8)
    router.save(path)
    loaded = BanditRouter.load(path)
    assert loaded.stats_for(2).pulls == 1
    assert loaded.stats_for(2).mean == pytest.approx(0.8)


def test_compute_reward_penalizes_cost():
    cheap = compute_reward(1.0, 0.001, cost_weight=0.5, cost_ref_usd=0.01)
    dear = compute_reward(1.0, 0.02, cost_weight=0.5, cost_ref_usd=0.01)
    assert cheap > dear
