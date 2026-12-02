from __future__ import annotations

import asyncio
import os
import time
from typing import Any

import pytest

from app.models.cache import DiskCache, cache_key
from app.models.config import load_config
from app.models.rate_limiter import TokenBucket, limiter_registry
from app.models.result import ModelResult
from app.models.wrapper import call_model, set_completion_fn
from tests.conftest import FakeRateLimitError, FakeResponse, FakeServerError


MESSAGES = [{"role": "user", "content": "Say hi in one word."}]


@pytest.mark.asyncio
async def test_t1_2_result_fields_filled(model_config):

    async def fake_completion(**kwargs: Any):
        await asyncio.sleep(0.01)
        return FakeResponse("hello", tokens_in=100, tokens_out=50)

    set_completion_fn(fake_completion)
    result = await call_model("small", MESSAGES, config=model_config, use_cache=False)

    assert isinstance(result, ModelResult)
    assert result.text == "hello"
    assert result.tokens_in == 100
    assert result.tokens_out == 50
    assert result.latency_ms > 0
    assert result.cost_usd >= 0
    assert result.model_name
    assert result.error is None
    assert result.ok


@pytest.mark.asyncio
async def test_t1_3_cost_matches_price_table(model_config):

    async def fake_completion(**kwargs: Any):
        return FakeResponse("ok", tokens_in=1_000_000, tokens_out=500_000)

    set_completion_fn(fake_completion)
    result = await call_model("small", MESSAGES, config=model_config, use_cache=False)


    expected = model_config.get_tier("small").cost_usd(1_000_000, 500_000)
    assert result.cost_usd == pytest.approx(expected)
    assert result.cost_usd == pytest.approx(2.0)


@pytest.mark.asyncio
async def test_t1_4_retries_on_429_then_succeeds(model_config):
    calls = {"n": 0}

    async def flaky(**kwargs: Any):
        calls["n"] += 1
        if calls["n"] < 3:
            raise FakeRateLimitError("rate limited")
        return FakeResponse("recovered")

    set_completion_fn(flaky)
    result = await call_model("medium", MESSAGES, config=model_config, use_cache=False)

    assert result.ok
    assert result.text == "recovered"
    assert calls["n"] == 3


@pytest.mark.asyncio
async def test_t1_4_retries_exhausted_returns_error(model_config):

    async def always_429(**kwargs: Any):
        raise FakeRateLimitError("still limited")

    set_completion_fn(always_429)

    result = await call_model("medium", MESSAGES, config=model_config, use_cache=False)

    assert not result.ok
    assert result.error
    assert result.text == ""
    assert "429" in result.error or "FakeRateLimitError" in result.error or "limited" in result.error


@pytest.mark.asyncio
async def test_t1_5_cache_hit_second_call(model_config, tmp_path):
    calls = {"n": 0}

    async def counting(**kwargs: Any):
        calls["n"] += 1
        await asyncio.sleep(0.02)
        return FakeResponse("cached-me", tokens_in=10, tokens_out=5)

    set_completion_fn(counting)

    r1 = await call_model("large", MESSAGES, config=model_config, use_cache=True)
    assert r1.ok and not r1.cached
    assert calls["n"] == 1

    t0 = time.perf_counter()
    r2 = await call_model("large", MESSAGES, config=model_config, use_cache=True)
    elapsed_ms = (time.perf_counter() - t0) * 1000

    assert r2.ok and r2.cached
    assert r2.text == "cached-me"
    assert calls["n"] == 1
    assert elapsed_ms < 50


@pytest.mark.asyncio
async def test_t1_6_bad_key_clean_error(model_config):

    async def auth_fail(**kwargs: Any):
        err = Exception("AuthenticationError: Invalid API key")
        err.status_code = 401
        raise err

    set_completion_fn(auth_fail)
    result = await call_model("large", MESSAGES, config=model_config, use_cache=False)

    assert isinstance(result, ModelResult)
    assert not result.ok
    assert result.error
    assert "Invalid API key" in result.error or "Authentication" in result.error


@pytest.mark.asyncio
async def test_t1_7_rate_limiter_spaces_calls():
    bucket = TokenBucket(rate=5.0, burst=1)
    t0 = time.perf_counter()
    for _ in range(3):
        await bucket.acquire()
    elapsed = time.perf_counter() - t0

    assert elapsed >= 0.35


@pytest.mark.asyncio
async def test_t1_7_backup_on_primary_429(model_config):
    seen: list[str] = []

    async def primary_fails_backup_ok(**kwargs: Any):
        model = kwargs["model"]
        seen.append(model)
        if model == "fake/small-primary":
            raise FakeRateLimitError("primary limited")
        return FakeResponse(f"from-{model}")

    set_completion_fn(primary_fails_backup_ok)
    result = await call_model("small", MESSAGES, config=model_config, use_cache=False)

    assert result.ok
    assert result.model_name == "fake/small-backup"
    assert "backup" in result.text
    assert "fake/small-primary" in seen
    assert "fake/small-backup" in seen


@pytest.mark.asyncio
async def test_retries_on_5xx(model_config):
    calls = {"n": 0}

    async def flaky_5xx(**kwargs: Any):
        calls["n"] += 1
        if calls["n"] == 1:
            raise FakeServerError("boom")
        return FakeResponse("after-500")

    set_completion_fn(flaky_5xx)
    result = await call_model("large", MESSAGES, config=model_config, use_cache=False)
    assert result.ok
    assert calls["n"] == 2


@pytest.mark.asyncio
async def test_unknown_tier_returns_error(model_config):
    result = await call_model("tiny", MESSAGES, config=model_config)
    assert not result.ok
    assert "Unknown tier" in (result.error or "")


def test_cache_key_stable():
    a = cache_key("m", MESSAGES, 0.0)
    b = cache_key("m", MESSAGES, 0.0)
    c = cache_key("m", MESSAGES, 0.5)
    assert a == b
    assert a != c


def test_disk_cache_roundtrip(tmp_path):
    cache = DiskCache(tmp_path / "c")
    key = "abc"
    cache.set(key, {"text": "hi"})
    assert cache.get(key) == {"text": "hi"}
    assert cache.get("missing") is None


def test_load_real_tiers_yaml():
    path = (
        __import__("pathlib").Path(__file__).resolve().parents[1]
        / "config"
        / "tiers.yaml"
    )
    cfg = load_config(path)
    for name in ("small", "medium", "large"):
        tier = cfg.get_tier(name)
        assert tier.model
        assert tier.price_per_1m_input >= 0
        assert tier.rate_limit.requests_per_second > 0


def _has_keys() -> bool:
    return bool(
        os.getenv("GROQ_API_KEY")
        and os.getenv("MISTRAL_API_KEY")
        and os.getenv("OPENAI_API_KEY")
    )


@pytest.mark.asyncio
@pytest.mark.skipif(not _has_keys(), reason="API keys not set in environment")
async def test_t1_1_live_each_tier_returns_text():
    from app.models.config import get_config

    cfg = get_config(reload=True)

    for tier in ("small", "medium", "large"):
        result = await call_model(
            tier,
            [{"role": "user", "content": "Reply with exactly: pong"}],
            config=cfg,
            use_cache=False,
            temperature=0.0,
        )
        assert result.ok, f"{tier} failed: {result.error}"
        assert result.text.strip(), f"{tier} empty text"
        assert result.latency_ms > 0
        assert result.cost_usd >= 0
