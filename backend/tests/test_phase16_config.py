"""Phase 16.3 — unified neuroroute.yaml drives models, prices, keys, risk."""

from __future__ import annotations

from pathlib import Path

import yaml

from app.estimator.risk import reset_risk_keywords, tag_risk
from app.models.config import get_config
from app.models.wrapper import _api_key_env_for
from neuroroute import NeuroRoute

BACKEND = Path(__file__).resolve().parents[1]
CONFIG = BACKEND / "config" / "neuroroute.yaml"


def test_t16_4_unified_yaml_loads_tiers_and_key_envs():
    router = NeuroRoute.from_config(CONFIG)
    cfg = get_config()
    assert "small" in cfg.tiers and "large" in cfg.tiers
    assert cfg.get_tier("small").api_key_env == "GROQ_API_KEY"
    assert cfg.get_tier("large").api_key_env == "OPENAI_API_KEY"
    assert _api_key_env_for("groq") == "GROQ_API_KEY"
    assert _api_key_env_for("openai") == "OPENAI_API_KEY"
    assert router.log_path is not None
    assert router.default_budget == 1.0


def test_t16_4_changing_price_in_yaml_changes_cost(tmp_path):
    raw = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    raw["tiers"]["small"]["price_per_1m_input"] = 1.0
    raw["tiers"]["small"]["price_per_1m_output"] = 2.0
    path = tmp_path / "neuroroute.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")

    NeuroRoute.from_config(path)
    tier = get_config().get_tier("small")
    assert tier.cost_usd(1_000_000, 1_000_000) == 3.0

    raw["tiers"]["small"]["price_per_1m_input"] = 10.0
    raw["tiers"]["small"]["price_per_1m_output"] = 20.0
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    NeuroRoute.from_config(path)
    tier2 = get_config().get_tier("small")
    assert tier2.cost_usd(1_000_000, 1_000_000) == 30.0


def test_t16_4_changing_model_name_in_yaml(tmp_path):
    raw = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    raw["tiers"]["small"]["model"] = "groq/custom-small-model"
    path = tmp_path / "neuroroute.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")

    NeuroRoute.from_config(path)
    assert get_config().get_tier("small").model == "groq/custom-small-model"


def test_t16_3_risk_keywords_from_yaml(tmp_path):
    raw = yaml.safe_load(CONFIG.read_text(encoding="utf-8"))
    raw["risk_keywords"] = ["zzunique-risk-token"]
    raw["risk_keywords_replace"] = True
    path = tmp_path / "neuroroute.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")

    try:
        NeuroRoute.from_config(path)
        assert tag_risk("please zzunique-risk-token now") == 1
        assert tag_risk("hello world") == 0
    finally:
        reset_risk_keywords()
