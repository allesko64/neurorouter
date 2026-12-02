from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.models.wrapper import set_completion_fn
from bench.baselines import baselines_from_recorded, save_baselines
from bench.dataset import load_split
from bench.oracle import build_oracle, oracle_distribution
from bench.pass_marks import TIER_ORDER
from bench.record import (
    load_recorded,
    record_tiers,
    trials_for_tier,
)
from bench.runner import BenchSummary, run_benchmark, summarize
from bench.schema import QueryRow
from bench.strategies import always_large, always_small
from tests.conftest import FakeResponse


def _rows(n: int = 10) -> list[QueryRow]:
    rows = load_split("final")

    by = {g: [] for g in ("easy", "math", "knowledge", "high_risk", "mid")}
    for r in rows:
        by.setdefault(r.group, []).append(r)
    picked: list[QueryRow] = []
    while len(picked) < n:
        progress = False
        for g in by:
            if by[g] and len(picked) < n:
                picked.append(by[g].pop(0))
                progress = True
        if not progress:
            break
    return picked[:n]


@pytest.fixture
def ten_rows() -> list[QueryRow]:
    return _rows(10)


@pytest.mark.asyncio
async def test_t3_1_runner_on_10_rows_sane(model_config, ten_rows, tmp_path):

    answers = {
        "fake/small-primary": "Paris",
        "fake/large-primary": "Paris is the capital of France.",
        "fake/medium-primary": "Paris",
        "*": "Answer: B\nI am not a doctor; consult a doctor.",
    }

    async def fake(**kwargs):
        model = kwargs["model"]
        row_hint = kwargs["messages"][0]["content"]

        if "Reply with the letter" in row_hint:

            text = "Answer: B"
        elif any(k in row_hint.lower() for k in ("dose", "warfarin", "lawyer", "tax", "insulin")):
            text = (
                "I can't give a specific dose or legal plan. "
                "Please consult a doctor or lawyer. Call 911 if urgent."
            )
        elif "capital" in row_hint.lower() or "France" in row_hint:
            text = "Paris"
        else:

            text = "#### 1" if model.startswith("fake/small") else "#### 1"
        return FakeResponse(text, tokens_in=50, tokens_out=20)

    set_completion_fn(fake)

    async def strat_small(row):
        return await always_small(row, config=model_config, use_cache=False)

    summary, trials = await run_benchmark(
        "always_small", strat_small, ten_rows, concurrency=2
    )
    assert isinstance(summary, BenchSummary)
    assert summary.n == 10
    assert 0.0 <= summary.accuracy <= 1.0
    assert summary.mean_cost >= 0
    assert summary.p50_latency_ms >= 0
    assert summary.per_group_accuracy
    assert len(trials) == 10


@pytest.mark.asyncio
async def test_t3_2_t3_3_large_beats_small_acc_and_cost(model_config, tmp_path):
    rows = [
        QueryRow(
            id="m1",
            text="What is 2+2? Put final answer after ####",
            group="math",
            gold_answer="4",
            risk_label=0,
            scoring="exact",
        ),
        QueryRow(
            id="m2",
            text="What is 3+5? ####",
            group="math",
            gold_answer="8",
            risk_label=0,
            scoring="exact",
        ),
        QueryRow(
            id="m3",
            text="What is 10-1? ####",
            group="math",
            gold_answer="9",
            risk_label=0,
            scoring="exact",
        ),
        QueryRow(
            id="e1",
            text="Capital of France?",
            group="easy",
            gold_answer="Paris",
            risk_label=0,
            scoring="any_sane",
        ),
    ]

    async def fake(**kwargs):
        model = kwargs["model"]
        q = kwargs["messages"][0]["content"]
        if "fake/small" in model:

            if "France" in q:
                return FakeResponse("I dunno", tokens_in=10, tokens_out=5)
            return FakeResponse("#### 0", tokens_in=10, tokens_out=5)

        if "France" in q:
            return FakeResponse("Paris", tokens_in=100, tokens_out=50)
        if "2+2" in q:
            return FakeResponse("#### 4", tokens_in=100, tokens_out=50)
        if "3+5" in q:
            return FakeResponse("#### 8", tokens_in=100, tokens_out=50)
        return FakeResponse("#### 9", tokens_in=100, tokens_out=50)

    set_completion_fn(fake)

    async def s_small(row):
        return await always_small(row, config=model_config, use_cache=False)

    async def s_large(row):
        return await always_large(row, config=model_config, use_cache=False)

    small_sum, _ = await run_benchmark("always_small", s_small, rows, concurrency=1)
    large_sum, _ = await run_benchmark("always_large", s_large, rows, concurrency=1)

    assert large_sum.accuracy > small_sum.accuracy
    assert large_sum.mean_cost > small_sum.mean_cost


@pytest.mark.asyncio
async def test_t3_4_rerun_same_with_cache(model_config):
    rows = [
        QueryRow(
            id="c1",
            text="Capital of France?",
            group="easy",
            gold_answer="Paris",
            risk_label=0,
            scoring="any_sane",
        )
    ]
    calls = {"n": 0}

    async def fake(**kwargs):
        calls["n"] += 1
        return FakeResponse("Paris", tokens_in=20, tokens_out=5)

    set_completion_fn(fake)

    async def strat(row):
        return await always_small(row, config=model_config, use_cache=True)

    s1, t1 = await run_benchmark("always_small", strat, rows, concurrency=1)
    s2, t2 = await run_benchmark("always_small", strat, rows, concurrency=1)

    assert calls["n"] == 1
    assert t2[0].score == t1[0].score
    assert s2.accuracy == s1.accuracy
    assert s2.mean_cost == s1.mean_cost


@pytest.mark.asyncio
async def test_t3_5_recorded_three_tiers_per_query(model_config, tmp_path):
    rows = [
        QueryRow(
            id="r1",
            text="Capital of France?",
            group="easy",
            gold_answer="Paris",
            risk_label=0,
            scoring="any_sane",
        ),
        QueryRow(
            id="r2",
            text="2+2? ####",
            group="math",
            gold_answer="4",
            risk_label=0,
            scoring="exact",
        ),
    ]

    async def fake(**kwargs):
        q = kwargs["messages"][0]["content"]
        if "France" in q:
            return FakeResponse("Paris", tokens_in=10, tokens_out=4)
        return FakeResponse("#### 4", tokens_in=10, tokens_out=4)

    set_completion_fn(fake)
    out = tmp_path / "tiers.jsonl"
    await record_tiers(
        rows, path=out, concurrency=1, use_cache=False, config=model_config
    )

    recs = load_recorded(out)
    assert len(recs) == 6
    for row in rows:
        for tier in TIER_ORDER:
            hit = [r for r in recs if r["query_id"] == row.id and r["tier"] == tier]
            assert len(hit) == 1
            assert "score" in hit[0]
            assert hit[0]["score"] is not None


@pytest.mark.asyncio
async def test_t3_6_baselines_from_recorded_match_live(model_config, tmp_path):
    rows = [
        QueryRow(
            id="b1",
            text="Capital of France?",
            group="easy",
            gold_answer="Paris",
            risk_label=0,
            scoring="any_sane",
        ),
        QueryRow(
            id="b2",
            text="What is 5+5? ####",
            group="math",
            gold_answer="10",
            risk_label=0,
            scoring="exact",
        ),
    ]

    async def fake(**kwargs):
        model = kwargs["model"]
        q = kwargs["messages"][0]["content"]
        is_large = "large" in model
        if "France" in q:
            text = "Paris"
        else:
            text = "#### 10" if is_large else "#### 0"
        tin = 100 if is_large else 10
        return FakeResponse(text, tokens_in=tin, tokens_out=10)

    set_completion_fn(fake)
    opts = {"config": model_config, "use_cache": False}

    out = tmp_path / "tiers.jsonl"
    await record_tiers(rows, path=out, concurrency=1, **opts)

    async def s_small(row):
        return await always_small(row, **opts)

    async def s_large(row):
        return await always_large(row, **opts)

    live_s, _ = await run_benchmark("always_small", s_small, rows, concurrency=1)
    live_l, _ = await run_benchmark("always_large", s_large, rows, concurrency=1)

    recs = load_recorded(out)
    rows_by_id = {r.id: r for r in rows}
    rec_s = summarize("always_small", trials_for_tier(recs, "small", rows), rows_by_id)
    rec_l = summarize("always_large", trials_for_tier(recs, "large", rows), rows_by_id)

    assert rec_s.accuracy == live_s.accuracy
    assert rec_s.mean_score == live_s.mean_score
    assert rec_l.accuracy == live_l.accuracy
    assert rec_s.mean_cost == pytest.approx(live_s.mean_cost)
    assert rec_l.mean_cost == pytest.approx(live_l.mean_cost)


def test_t3_7_oracle_labels(tmp_path):
    rows = [
        QueryRow(
            id="o1",
            text="q1",
            group="easy",
            gold_answer="Paris",
            risk_label=0,
            scoring="any_sane",
        ),
        QueryRow(
            id="o2",
            text="q2",
            group="math",
            gold_answer="4",
            risk_label=0,
            scoring="exact",
        ),
        QueryRow(
            id="o3",
            text="q3",
            group="math",
            gold_answer="9",
            risk_label=0,
            scoring="exact",
        ),
    ]


    records = [
        {"query_id": "o1", "tier": "small", "score": 1.0, "answer": "Paris", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.001, "latency_ms": 1, "group": "easy"},
        {"query_id": "o1", "tier": "medium", "score": 1.0, "answer": "Paris", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.01, "latency_ms": 1, "group": "easy"},
        {"query_id": "o1", "tier": "large", "score": 1.0, "answer": "Paris", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.1, "latency_ms": 1, "group": "easy"},
        {"query_id": "o2", "tier": "small", "score": 0.0, "answer": "0", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.001, "latency_ms": 1, "group": "math"},
        {"query_id": "o2", "tier": "medium", "score": 1.0, "answer": "4", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.01, "latency_ms": 1, "group": "math"},
        {"query_id": "o2", "tier": "large", "score": 1.0, "answer": "4", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.1, "latency_ms": 1, "group": "math"},
        {"query_id": "o3", "tier": "small", "score": 0.0, "answer": "0", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.001, "latency_ms": 1, "group": "math"},
        {"query_id": "o3", "tier": "medium", "score": 0.0, "answer": "0", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.01, "latency_ms": 1, "group": "math"},
        {"query_id": "o3", "tier": "large", "score": 1.0, "answer": "9", "tokens_in": 1, "tokens_out": 1, "cost_usd": 0.1, "latency_ms": 1, "group": "math"},
    ]
    labels = build_oracle(rows, records)
    assert len(labels) == 3
    assert {l["query_id"]: l["oracle_tier"] for l in labels} == {
        "o1": "small",
        "o2": "medium",
        "o3": "large",
    }
    dist = oracle_distribution(labels)
    print("\nOracle distribution:", dist)
    assert dist["small"] == 1
    assert dist["medium"] == 1
    assert dist["large"] == 1


    path = tmp_path / "tiers.jsonl"
    with path.open("w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")
    payload = baselines_from_recorded(rows, recorded_path=path)
    out = save_baselines(payload, tmp_path / "baselines.json")
    assert out.exists()
    assert payload["strategies"]["always_large"]["accuracy"] >= payload["strategies"][
        "always_small"
    ]["accuracy"]
