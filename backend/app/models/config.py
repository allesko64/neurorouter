from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


_DEFAULT_CONFIG_PATH = (
    Path(__file__).resolve().parents[2] / "config" / "tiers.yaml"
)


@dataclass(frozen=True)
class RateLimitConfig:
    requests_per_second: float
    burst: int = 1


@dataclass(frozen=True)
class TierConfig:
    name: str
    model: str
    backup: str | None
    price_per_1m_input: float
    price_per_1m_output: float
    rate_limit: RateLimitConfig

    params: dict[str, Any]
    # Name of the env var that holds this tier's API key (never the secret itself).
    api_key_env: str | None = None

    def cost_usd(self, tokens_in: int, tokens_out: int) -> float:
        return (
            tokens_in / 1_000_000 * self.price_per_1m_input
            + tokens_out / 1_000_000 * self.price_per_1m_output
        )


@dataclass(frozen=True)
class DefaultsConfig:
    timeout_s: float
    max_retries: int
    retry_base_delay_s: float
    cache_dir: str


@dataclass(frozen=True)
class ModelConfig:
    defaults: DefaultsConfig
    tiers: dict[str, TierConfig]

    def get_tier(self, tier: str) -> TierConfig:
        if tier not in self.tiers:
            known = ", ".join(sorted(self.tiers))
            raise KeyError(f"Unknown tier '{tier}'. Known: {known}")
        return self.tiers[tier]


def _parse_tier(name: str, raw: dict[str, Any]) -> TierConfig:
    rl = raw.get("rate_limit") or {}
    key_env = raw.get("api_key_env") or raw.get("api_key_env_var")
    return TierConfig(
        name=name,
        model=raw["model"],
        backup=raw.get("backup"),
        price_per_1m_input=float(raw["price_per_1m_input"]),
        price_per_1m_output=float(raw["price_per_1m_output"]),
        rate_limit=RateLimitConfig(
            requests_per_second=float(rl.get("requests_per_second", 1.0)),
            burst=int(rl.get("burst", 1)),
        ),
        params=dict(raw.get("params") or {}),
        api_key_env=str(key_env) if key_env else None,
    )


def load_config_from_mapping(raw: dict[str, Any]) -> ModelConfig:
    defaults_raw = raw.get("defaults") or {}
    defaults = DefaultsConfig(
        timeout_s=float(defaults_raw.get("timeout_s", 60)),
        max_retries=int(defaults_raw.get("max_retries", 3)),
        retry_base_delay_s=float(defaults_raw.get("retry_base_delay_s", 1.0)),
        cache_dir=str(defaults_raw.get("cache_dir", ".cache/model_calls")),
    )

    tiers = {
        name: _parse_tier(name, tier_raw)
        for name, tier_raw in (raw.get("tiers") or {}).items()
    }
    if not tiers:
        raise ValueError("config has no tiers")
    return ModelConfig(defaults=defaults, tiers=tiers)


def load_config(path: str | Path | None = None) -> ModelConfig:
    config_path = Path(path) if path else _DEFAULT_CONFIG_PATH
    with config_path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    return load_config_from_mapping(raw)


_CONFIG: ModelConfig | None = None


def set_config(config: ModelConfig) -> None:
    global _CONFIG
    _CONFIG = config


def get_config(path: str | Path | None = None, *, reload: bool = False) -> ModelConfig:
    global _CONFIG
    if _CONFIG is None or reload or path is not None:
        _CONFIG = load_config(path)
    return _CONFIG
