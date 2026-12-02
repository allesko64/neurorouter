from __future__ import annotations

import asyncio
import json

import pytest

from bench.phase11 import (
    BENCHMARK_PATH,
    FRONTEND_PUBLIC,
    PARETO_HTML_PATH,
    run_phase11,
)


@pytest.fixture(scope="module")
def payload():
    return asyncio.run(run_phase11(n_final=200, threshold=0.55))


def test_t11_1_same_200_rows(payload):
    ids = payload["query_ids"]
    assert len(ids) == 200
    assert len(set(ids)) == 200
    for name in ("always_small", "always_large", "neuroroute"):
        assert payload["strategies"][name]["n"] == 200
    live_ids = payload["live_confirmation"]["query_ids"]
    assert live_ids == ids


def test_t11_2_cost_sums_from_logs(payload):
    logging = payload["logging"]
    assert logging["n_rows"] == 200
    assert logging["cost_sum_matches"] is True
    assert logging["logged_total_cost"] == pytest.approx(
        payload["strategies"]["neuroroute"]["total_cost"], abs=1e-12
    )


def test_t11_3_neuroroute_cheaper_than_large(payload):
    neuro = payload["strategies"]["neuroroute"]
    large = payload["strategies"]["always_large"]
    small = payload["strategies"]["always_small"]
    assert neuro["mean_cost"] < large["mean_cost"]
    assert neuro["accuracy"] + 1e-9 >= small["accuracy"] - 0.05


def test_t11_4_pareto_better_than_baseline_line(payload):
    assert PARETO_HTML_PATH.exists()
    html = PARETO_HTML_PATH.read_text(encoding="utf-8")
    assert "Cost vs Accuracy" in html
    assert "neuroroute@1.0" in html or "neuroroute@" in html
    dom = payload["pareto_dominance"]
    assert "better_than_baseline_line" in dom
    assert dom["better_than_baseline_line"] is True
    assert len(payload["pareto"]) >= 4


def test_t11_5_results_load_without_api(payload):
    assert BENCHMARK_PATH.exists()
    assert FRONTEND_PUBLIC.exists()
    disk = json.loads(BENCHMARK_PATH.read_text(encoding="utf-8"))
    pub = json.loads(FRONTEND_PUBLIC.read_text(encoding="utf-8"))
    assert disk["headline"]
    assert pub["headline"] == disk["headline"]
    assert "strategies" in disk
    assert disk["n"] == 200
