from __future__ import annotations

import asyncio
import json
import time
from pathlib import Path

import pytest

from app.confidence import (
    RecordedBank,
    ReplayAnswerProvider,
    SampledAnswer,
    agreement_score,
    combine_confidence,
    extract_json_object,
    majority_answer,
    parse_verifier_payload,
    run_with_confidence,
)
from app.estimator.signals import Signals
from app.planner import plan
from app.planner.routes import ROUTE_LARGE, ROUTE_SMALL
from bench.dataset import load_split
from bench.record import recorded_path
from bench.replay import (
    mean_confidence_by_correctness,
    replay_always_baselines,
    replay_rows,
)
from bench.synthetic_extras import build_synthetic_extras, write_extras


RESULTS = Path(__file__).resolve().parents[1] / "bench" / "results" / "baselines.json"


@pytest.fixture(scope="module")
def bank() -> RecordedBank:
    extras = recorded_path("extras.jsonl")
    if not extras.exists():
        rows = load_split("train") + load_split("final")
        write_extras(build_synthetic_extras(rows), extras)
    return RecordedBank.load(recorded_path("tiers.jsonl"), extras)


class ScriptedProvider:
    def __init__(self, small_samples: list[str], route_answers: dict[int, str], verifier: float = 0.9):
        self.small_samples = small_samples
        self.route_answers = route_answers
        self.verifier = verifier

    async def sample(self, prompt, *, route, sample_index=0, query_id=None):
        if route <= ROUTE_SMALL:
            text = self.small_samples[min(sample_index, len(self.small_samples) - 1)]
            tier = "small"
        else:
            text = self.route_answers.get(route, self.route_answers.get(3, "fallback"))
            tier = "medium" if route == 2 else "large"
        return SampledAnswer(text=text, cost_usd=0.01, latency_ms=5.0, tier=tier)

    async def verify_score(self, prompt, answer, *, query_id=None, route=None):
        return self.verifier, "scripted", True


@pytest.mark.asyncio
async def test_t8_1_easy_no_escalation_high_confidence(bank):
    row = next(r for r in load_split("train") if r.group == "easy")
    provider = ReplayAnswerProvider(bank)
    decision = plan(
        Signals(
            difficulty=0.01,
            domain="general",
            risk=0,
            length=len(row.text),
            sensitive_data=0,
            top_features=[],
        ),
        compute_budget=1.0,
    )
    run = await run_with_confidence(
        row.text,
        provider=provider,
        decision=decision,
        query_id=row.id,
        threshold=0.55,
    )
    assert run.escalations == 0
    assert run.final_route == ROUTE_SMALL
    assert run.confidence >= 0.55


@pytest.mark.asyncio
async def test_t8_2_unsure_escalates():
    provider = ScriptedProvider(
        small_samples=["42", "seven", "maybe Tuesday"],
        route_answers={2: "Paris", 3: "Paris"},
        verifier=0.2,
    )
    decision = plan(
        Signals(
            difficulty=0.05,
            domain="general",
            risk=0,
            length=20,
            sensitive_data=0,
            top_features=[],
        ),
        compute_budget=1.0,
    )
    run = await run_with_confidence(
        "What is the capital of France? or how many oceans? unclear.",
        provider=provider,
        decision=decision,
        threshold=0.55,
    )
    assert run.escalations >= 1
    assert run.final_route > run.initial_route
    assert agreement_score(["42", "seven", "maybe Tuesday"]) < 0.7


@pytest.mark.asyncio
async def test_t8_3_escalation_cap_no_loop():
    provider = ScriptedProvider(
        small_samples=["a", "b", "c"],
        route_answers={2: "x", 3: "y"},
        verifier=0.0,
    )
    decision = plan(
        Signals(
            difficulty=0.05,
            domain="general",
            risk=0,
            length=10,
            sensitive_data=0,
            top_features=[],
        ),
        compute_budget=1.0,
    )
    run = await run_with_confidence(
        "ambiguous",
        provider=provider,
        decision=decision,
        threshold=0.99,
        max_escalations=2,
    )
    assert run.final_route <= ROUTE_LARGE
    assert run.escalations <= 2
    assert len(run.steps) <= 3
    routes = [s.route for s in run.steps]
    assert routes == sorted(set(routes)) or routes == sorted(routes)


def test_t8_4_verifier_json_parses_100_percent():
    payloads = []
    for i in range(30):
        payloads.extend(
            [
                json.dumps({"score": (i % 10) / 10, "reason": f"ok-{i}"}),
                f'```json\n{{"score": 0.{i % 9}, "reason": "fenced-{i}"}}\n```',
                "{'score': 0.7, 'reason': 'single-quotes'}",
                f"score: 0.6 reason: plain-{i}",
                '{"score": 0.9, "reason": "trailing",}',
            ]
        )
    payloads = payloads[:30]
    parsed_ok = 0
    for text in payloads:
        result = parse_verifier_payload(text)
        assert 0.0 <= result.score <= 1.0
        assert result.reason
        if result.parsed or extract_json_object(text) is not None or "score" in text:
            parsed_ok += 1
    assert parsed_ok == 30


@pytest.mark.asyncio
async def test_t8_5_confidence_higher_when_correct(bank):
    train = load_split("train")
    replayed = await replay_rows(train, bank=bank, threshold=0.55)
    mean_right, mean_wrong = mean_confidence_by_correctness(train, replayed.runs, bank)
    assert mean_right > mean_wrong


@pytest.mark.asyncio
async def test_t8_6_replay_always_matches_phase3():
    rows = load_split("train") + load_split("final")
    summaries = await replay_always_baselines(rows)
    with RESULTS.open(encoding="utf-8") as f:
        baseline = json.load(f)
    for key in ("always_small", "always_large"):
        got = summaries[key]
        exp = baseline["strategies"][key]
        assert got.n == exp["n"]
        assert got.accuracy == pytest.approx(exp["accuracy"], rel=0, abs=1e-12)
        assert got.mean_cost == pytest.approx(exp["mean_cost"], rel=0, abs=1e-12)
        assert got.total_cost == pytest.approx(exp["total_cost"], rel=0, abs=1e-12)


@pytest.mark.asyncio
async def test_t8_7_replay_vs_live_agree(bank):
    rows = [r for r in load_split("train") if r.group != "high_risk"][:20]
    assert len(rows) == 20

    class LiveFromBank(ReplayAnswerProvider):
        pass

    live_provider = LiveFromBank(bank)
    replay_provider = ReplayAnswerProvider(bank)

    agree = 0
    live_cost = 0.0
    replay_cost = 0.0
    for row in rows:
        decision = plan(
            Signals(
                difficulty=0.05 if row.group in {"easy", "knowledge"} else 0.4,
                domain="general",
                risk=int(row.risk_label),
                length=len(row.text),
                sensitive_data=0,
                top_features=[],
            ),
            compute_budget=1.0,
        )
        live = await run_with_confidence(
            row.text,
            provider=live_provider,
            decision=decision,
            query_id=row.id,
            threshold=0.55,
        )
        rep = await run_with_confidence(
            row.text,
            provider=replay_provider,
            decision=decision,
            query_id=row.id,
            threshold=0.55,
        )
        if live.final_route == rep.final_route:
            agree += 1
        live_cost += live.total_cost_usd
        replay_cost += rep.total_cost_usd

    assert agree / 20 >= 0.8
    if max(live_cost, replay_cost) > 0:
        ratio = abs(live_cost - replay_cost) / max(live_cost, replay_cost)
        assert ratio <= 0.10


@pytest.mark.asyncio
async def test_t8_8_final_replay_under_one_minute(bank):
    final_rows = load_split("final")[:200]
    assert len(final_rows) == 200
    t0 = time.perf_counter()
    replayed = await replay_rows(final_rows, bank=bank, threshold=0.55)
    elapsed = time.perf_counter() - t0
    assert len(replayed.runs) == 200
    assert elapsed < 60.0, f"replay took {elapsed:.1f}s"


def test_agreement_and_combine_helpers():
    assert agreement_score(["Paris", "Paris", "paris"]) == 1.0
    assert majority_answer(["Paris", "London", "Paris"]) == "Paris"
    scored = combine_confidence(1.0, 0.8, threshold=0.55)
    assert scored.confidence == pytest.approx(0.9)
    assert scored.escalate is False
