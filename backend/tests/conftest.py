from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml


BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))


@pytest.fixture
def tiers_yaml(tmp_path: Path) -> Path:
    data = {
        "defaults": {
            "timeout_s": 5,
            "max_retries": 2,
            "retry_base_delay_s": 0.01,
            "cache_dir": str(tmp_path / "cache"),
        },
        "tiers": {
            "small": {
                "model": "fake/small-primary",
                "backup": "fake/small-backup",
                "price_per_1m_input": 1.0,
                "price_per_1m_output": 2.0,
                "rate_limit": {"requests_per_second": 100.0, "burst": 10},
            },
            "medium": {
                "model": "fake/medium-primary",
                "backup": None,
                "price_per_1m_input": 3.0,
                "price_per_1m_output": 6.0,
                "rate_limit": {"requests_per_second": 100.0, "burst": 10},
            },
            "large": {
                "model": "fake/large-primary",
                "backup": None,
                "price_per_1m_input": 10.0,
                "price_per_1m_output": 20.0,
                "rate_limit": {"requests_per_second": 100.0, "burst": 10},
            },
        },
    }
    path = tmp_path / "tiers.yaml"
    path.write_text(yaml.dump(data), encoding="utf-8")
    return path


@pytest.fixture
def model_config(tiers_yaml: Path):
    from app.models.config import load_config

    return load_config(tiers_yaml)


@pytest.fixture(autouse=True)
def _reset_wrapper_hooks():
    from app.models.rate_limiter import limiter_registry
    from app.models.wrapper import set_completion_fn

    set_completion_fn(None)
    limiter_registry.reset()
    yield
    set_completion_fn(None)
    limiter_registry.reset()


@pytest.fixture(autouse=True)
def _reset_bandit_between_tests():
    """API lifespan can enable bandit from YAML; keep planner unit tests isolated."""
    from app.planner.bandit import BanditConfig, set_bandit_config

    set_bandit_config(BanditConfig(enabled=False))
    yield
    set_bandit_config(BanditConfig(enabled=False))


class FakeResponse:
    def __init__(self, text: str, tokens_in: int = 10, tokens_out: int = 5):
        self.choices = [type("C", (), {"message": type("M", (), {"content": text})()})()]
        self.usage = type(
            "U",
            (),
            {"prompt_tokens": tokens_in, "completion_tokens": tokens_out},
        )()


class FakeRateLimitError(Exception):
    status_code = 429


class FakeServerError(Exception):
    status_code = 500
