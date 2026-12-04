from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path
from typing import Any, Callable, Awaitable

from dotenv import load_dotenv

from app.models.cache import DiskCache, cache_key
from app.models.config import ModelConfig, TierConfig, get_config
from app.models.rate_limiter import limiter_registry
from app.models.result import ModelResult

load_dotenv()

logger = logging.getLogger(__name__)


CompletionFn = Callable[..., Awaitable[Any]]
_completion_fn: CompletionFn | None = None


def set_completion_fn(fn: CompletionFn | None) -> None:
    global _completion_fn
    _completion_fn = fn


_PROVIDER_BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "mistral": "https://api.mistral.ai/v1",
    "openai": "https://api.openai.com/v1",
}

_PROVIDER_ENV = {
    "groq": "GROQ_API_KEY",
    "mistral": "MISTRAL_API_KEY",
    "openai": "OPENAI_API_KEY",
}

# Optional per-provider env-var overrides from neuroroute.yaml (api_key_env).
_PROVIDER_ENV_OVERRIDES: dict[str, str] = {}

_clients: dict[str, Any] = {}


def configure_provider_api_key_envs(mapping: dict[str, str]) -> None:
    """Map provider name -> env var that holds the API key. Clears cached clients."""
    _PROVIDER_ENV_OVERRIDES.clear()
    _PROVIDER_ENV_OVERRIDES.update(
        {
            str(k).strip().lower(): str(v).strip()
            for k, v in (mapping or {}).items()
            if str(k).strip() and str(v).strip()
        }
    )
    _clients.clear()


def _provider_key(model: str) -> str:
    if "/" in model:
        return model.split("/", 1)[0]
    return model


def _split_model(model: str) -> tuple[str, str]:
    """Map LiteLLM-style `provider/model` ids to OpenAI-compatible client calls."""
    if "/" not in model:
        return "openai", model
    provider, rest = model.split("/", 1)
    return provider, rest


def _api_key_env_for(provider: str) -> str:
    return _PROVIDER_ENV_OVERRIDES.get(provider) or _PROVIDER_ENV[provider]


def _get_client(provider: str):
    import os

    from openai import AsyncOpenAI

    if provider in _clients:
        return _clients[provider]
    if provider not in _PROVIDER_BASE_URLS:
        raise ValueError(f"Unsupported provider '{provider}'")
    api_key = os.getenv(_api_key_env_for(provider), "")
    client = AsyncOpenAI(
        api_key=api_key or "missing-key",
        base_url=_PROVIDER_BASE_URLS[provider],
    )
    _clients[provider] = client
    return client


async def _openai_compatible_completion(
    *,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float,
    **extra: Any,
) -> Any:
    provider, model_id = _split_model(model)
    client = _get_client(provider)
    # Drop LiteLLM-only knobs that OpenAI SDKs may reject.
    params = {
        k: v
        for k, v in extra.items()
        if k
        not in {
            "caching",
            "mock_response",
            "api_base",
            "custom_llm_provider",
        }
    }
    # Newer OpenAI chat models reject `max_tokens`; prefer `max_completion_tokens`.
    if provider == "openai" and "max_tokens" in params and "max_completion_tokens" not in params:
        params["max_completion_tokens"] = params.pop("max_tokens")
    return await client.chat.completions.create(
        model=model_id,
        messages=messages,
        temperature=temperature,
        **params,
    )


def _get_completion_fn() -> CompletionFn:
    if _completion_fn is not None:
        return _completion_fn
    # Avoid importing litellm (adds ~200MB+ RSS and OOMs Render free 512MB).
    return _openai_compatible_completion


def _is_retryable(exc: BaseException) -> bool:
    status = getattr(exc, "status_code", None)
    if status is None:
        status = getattr(exc, "code", None)
    try:
        status_i = int(status) if status is not None else None
    except (TypeError, ValueError):
        status_i = None

    if status_i == 429:
        return True
    if status_i is not None and 500 <= status_i < 600:
        return True

    name = type(exc).__name__.lower()
    msg = str(exc).lower()
    if "ratelimit" in name or "rate limit" in msg or "429" in msg:
        return True
    if "internalserver" in name or "serviceunavailable" in name:
        return True
    return False


def _is_rate_limit(exc: BaseException) -> bool:
    status = getattr(exc, "status_code", None)
    try:
        if status is not None and int(status) == 429:
            return True
    except (TypeError, ValueError):
        pass
    msg = str(exc).lower()
    name = type(exc).__name__.lower()
    return "429" in msg or "ratelimit" in name or "rate limit" in msg


def _extract_usage(response: Any) -> tuple[int, int]:
    usage = getattr(response, "usage", None)
    if usage is None and isinstance(response, dict):
        usage = response.get("usage")
    if usage is None:
        return 0, 0
    if isinstance(usage, dict):
        return int(usage.get("prompt_tokens") or 0), int(usage.get("completion_tokens") or 0)
    return (
        int(getattr(usage, "prompt_tokens", 0) or 0),
        int(getattr(usage, "completion_tokens", 0) or 0),
    )


def _extract_text(response: Any) -> str:
    choices = getattr(response, "choices", None)
    if choices is None and isinstance(response, dict):
        choices = response.get("choices")
    if not choices:
        return ""
    choice0 = choices[0]
    message = getattr(choice0, "message", None)
    content = None
    reasoning = None
    if message is None and isinstance(choice0, dict):
        message = choice0.get("message") or {}
    if isinstance(message, dict):
        content = message.get("content")
        reasoning = message.get("reasoning") or message.get("reasoning_content")
    else:
        content = getattr(message, "content", None)
        reasoning = getattr(message, "reasoning", None) or getattr(
            message, "reasoning_content", None
        )
    text = (content or "").strip()
    if text:
        return text
    # Some reasoning models spend the budget on `reasoning` and leave content empty.
    return (reasoning or "").strip()


async def _sleep_backoff(attempt: int, base: float) -> None:

    delay = base * (2**attempt)
    await asyncio.sleep(delay)


async def _call_once(
    *,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float,
    timeout_s: float,
    extra: dict[str, Any],
) -> Any:
    fn = _get_completion_fn()
    return await asyncio.wait_for(
        fn(
            model=model,
            messages=messages,
            temperature=temperature,
            **extra,
        ),
        timeout=timeout_s,
    )


async def _call_with_retries(
    *,
    model: str,
    messages: list[dict[str, Any]],
    temperature: float,
    timeout_s: float,
    max_retries: int,
    retry_base_delay_s: float,
    extra: dict[str, Any],
) -> Any:
    last_exc: BaseException | None = None
    attempts = max_retries + 1
    for attempt in range(attempts):
        try:
            return await _call_once(
                model=model,
                messages=messages,
                temperature=temperature,
                timeout_s=timeout_s,
                extra=extra,
            )
        except asyncio.TimeoutError as exc:
            last_exc = exc
            if attempt >= max_retries:
                break
            await _sleep_backoff(attempt, retry_base_delay_s)
        except Exception as exc:
            last_exc = exc
            if not _is_retryable(exc) or attempt >= max_retries:
                break
            await _sleep_backoff(attempt, retry_base_delay_s)
    assert last_exc is not None
    raise last_exc


def _result_from_response(
    response: Any,
    *,
    tier_cfg: TierConfig,
    model_name: str,
    latency_ms: float,
    cached: bool = False,
) -> ModelResult:
    text = _extract_text(response)
    tokens_in, tokens_out = _extract_usage(response)
    cost = tier_cfg.cost_usd(tokens_in, tokens_out)
    return ModelResult(
        text=text,
        tokens_in=tokens_in,
        tokens_out=tokens_out,
        cost_usd=cost,
        latency_ms=latency_ms,
        model_name=model_name,
        error=None if text else "empty_response",
        cached=cached,
        tier=tier_cfg.name,
    )


async def call_model(
    tier: str,
    messages: list[dict[str, Any]],
    *,
    temperature: float = 0.0,
    use_cache: bool = True,
    config: ModelConfig | None = None,
    **opts: Any,
) -> ModelResult:
    t0 = time.perf_counter()
    cfg = config or get_config()

    try:
        tier_cfg = cfg.get_tier(tier)
    except KeyError as exc:
        return ModelResult.from_error(
            error=str(exc),
            latency_ms=(time.perf_counter() - t0) * 1000,
            tier=tier,
        )

    timeout_s = float(opts.pop("timeout_s", cfg.defaults.timeout_s))
    max_retries = int(opts.pop("max_retries", cfg.defaults.max_retries))
    retry_base = float(opts.pop("retry_base_delay_s", cfg.defaults.retry_base_delay_s))
    skip_rate_limit = bool(opts.pop("skip_rate_limit", False))
    force_backup = bool(opts.pop("force_backup", False))


    call_opts = {**tier_cfg.params, **opts}

    cache_dir = Path(cfg.defaults.cache_dir)
    disk_cache = DiskCache(cache_dir)

    primary = tier_cfg.backup if force_backup and tier_cfg.backup else tier_cfg.model
    models_to_try = [primary]
    if tier_cfg.backup and tier_cfg.backup not in models_to_try:
        models_to_try.append(tier_cfg.backup)


    key = cache_key(tier_cfg.model, messages, temperature)
    if use_cache:
        hit = disk_cache.get(key)
        if hit is not None:
            latency_ms = (time.perf_counter() - t0) * 1000
            return ModelResult(
                text=hit.get("text", ""),
                tokens_in=int(hit.get("tokens_in", 0)),
                tokens_out=int(hit.get("tokens_out", 0)),
                cost_usd=float(hit.get("cost_usd", 0.0)),
                latency_ms=latency_ms,
                model_name=str(hit.get("model_name", tier_cfg.model)),
                error=hit.get("error"),
                cached=True,
                tier=tier,
            )

    last_error = "unknown_error"
    for model_name in models_to_try:
        if not skip_rate_limit:
            await limiter_registry.acquire(
                _provider_key(model_name),
                rate=tier_cfg.rate_limit.requests_per_second,
                burst=tier_cfg.rate_limit.burst,
            )

        try:
            response = await _call_with_retries(
                model=model_name,
                messages=messages,
                temperature=temperature,
                timeout_s=timeout_s,
                max_retries=max_retries,
                retry_base_delay_s=retry_base,
                extra=call_opts,
            )
            latency_ms = (time.perf_counter() - t0) * 1000
            result = _result_from_response(
                response,
                tier_cfg=tier_cfg,
                model_name=model_name,
                latency_ms=latency_ms,
            )
            if use_cache and result.ok:
                disk_cache.set(
                    key,
                    {
                        "text": result.text,
                        "tokens_in": result.tokens_in,
                        "tokens_out": result.tokens_out,
                        "cost_usd": result.cost_usd,
                        "model_name": result.model_name,
                        "error": result.error,
                    },
                )
            return result
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            logger.warning("call_model tier=%s model=%s failed: %s", tier, model_name, last_error)

            if model_name == models_to_try[-1]:
                break
            if not _is_rate_limit(exc) and not _is_retryable(exc):

                continue
            continue

    latency_ms = (time.perf_counter() - t0) * 1000
    return ModelResult.from_error(
        error=last_error,
        model_name=models_to_try[-1],
        tier=tier,
        latency_ms=latency_ms,
    )

