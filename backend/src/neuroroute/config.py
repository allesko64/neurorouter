"""Load Phase-16 package config — unified YAML or legacy path pointers."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from neuroroute._compat import backend_root, ensure_backend_on_path


@dataclass(frozen=True)
class PackageConfig:
    path: Path
    default_budget: float = 1.0
    log_path: Path | None = None
    unified: bool = False
    raw: dict[str, Any] = field(default_factory=dict)
    # Legacy path mode (still supported)
    tiers_path: Path | None = None
    confidence_path: Path | None = None
    policy_path: Path | None = None
    risk_keywords: list[str] = field(default_factory=list)
    risk_keywords_replace: bool = False


def _resolve(base: Path, raw: str | Path | None, fallback: Path) -> Path:
    if raw is None or str(raw).strip() == "":
        return fallback
    p = Path(raw)
    if p.is_absolute():
        return p
    cand = (base / p).resolve()
    if cand.exists():
        return cand
    return (backend_root() / p).resolve()


def _looks_unified(raw: dict[str, Any]) -> bool:
    tiers = raw.get("tiers")
    if not isinstance(tiers, dict) or not tiers:
        return False
    # Unified files define models inline; legacy neuroroute.yaml only has *_path keys.
    sample = next(iter(tiers.values()))
    return isinstance(sample, dict) and "model" in sample


def load_package_config(path: str | Path) -> PackageConfig:
    cfg_path = Path(path).expanduser().resolve()
    if not cfg_path.exists():
        raise FileNotFoundError(f"config not found: {cfg_path}")

    with cfg_path.open(encoding="utf-8") as f:
        raw: dict[str, Any] = yaml.safe_load(f) or {}

    base = cfg_path.parent
    default_tiers = backend_root() / "config" / "tiers.yaml"
    default_conf = backend_root() / "config" / "confidence.yaml"
    default_policy = backend_root() / "config" / "policy.yaml"

    log_raw = raw.get("log_path")
    log_path = None
    if log_raw:
        lp = Path(str(log_raw))
        log_path = lp if lp.is_absolute() else (base / lp).resolve()

    keywords = [str(k) for k in (raw.get("risk_keywords") or []) if str(k).strip()]

    if _looks_unified(raw):
        return PackageConfig(
            path=cfg_path,
            default_budget=float(raw.get("default_budget", 1.0)),
            log_path=log_path,
            unified=True,
            raw=raw,
            risk_keywords=keywords,
            risk_keywords_replace=bool(raw.get("risk_keywords_replace", False)),
        )

    # Legacy: pointers to split YAML files (or a bare tiers.yaml).
    if "tiers" in raw and "tiers_path" not in raw and not _looks_unified(raw):
        tiers_path = cfg_path
    else:
        tiers_path = _resolve(base, raw.get("tiers_path"), default_tiers)

    return PackageConfig(
        path=cfg_path,
        default_budget=float(raw.get("default_budget", 1.0)),
        log_path=log_path,
        unified=False,
        raw=raw,
        tiers_path=tiers_path,
        confidence_path=_resolve(base, raw.get("confidence_path"), default_conf),
        policy_path=_resolve(base, raw.get("policy_path"), default_policy),
        risk_keywords=keywords,
        risk_keywords_replace=bool(raw.get("risk_keywords_replace", False)),
    )


def apply_package_config(pkg: PackageConfig) -> Any:
    """Push package YAML into the live brain singletons. Returns ConfidenceConfig."""
    ensure_backend_on_path()

    from app.confidence.combine import (
        get_confidence_config,
        load_confidence_config_from_mapping,
        set_confidence_config,
    )
    from app.estimator.risk import set_risk_keywords
    from app.models.config import (
        get_config,
        load_config_from_mapping,
        set_config,
    )
    from app.models.wrapper import configure_provider_api_key_envs
    from app.planner.policy import get_policy, load_policy_from_mapping, set_policy

    if pkg.unified:
        model_cfg = load_config_from_mapping(pkg.raw)
        set_config(model_cfg)

        conf_raw = pkg.raw.get("confidence")
        if isinstance(conf_raw, dict):
            conf = load_confidence_config_from_mapping(conf_raw)
        else:
            conf = get_confidence_config(
                backend_root() / "config" / "confidence.yaml", reload=True
            )
        set_confidence_config(conf)

        default_policy_path = backend_root() / "config" / "policy.yaml"
        with default_policy_path.open(encoding="utf-8") as f:
            default_policy = yaml.safe_load(f) or {}
        if pkg.raw.get("rules") or pkg.raw.get("thresholds"):
            policy_raw = {
                "thresholds": pkg.raw.get("thresholds")
                or default_policy.get("thresholds")
                or {},
                "rules": pkg.raw.get("rules") or default_policy.get("rules") or [],
            }
            set_policy(load_policy_from_mapping(policy_raw))
        else:
            get_policy(default_policy_path, reload=True)
    else:
        assert pkg.tiers_path and pkg.policy_path and pkg.confidence_path
        get_config(pkg.tiers_path, reload=True)
        get_policy(pkg.policy_path, reload=True)
        conf = get_confidence_config(pkg.confidence_path, reload=True)
        set_confidence_config(conf)

    # Provider API key env vars from tier.api_key_env (YAML never holds secrets).
    from app.models.config import get_config as _gc

    live = _gc()
    provider_envs: dict[str, str] = {}
    for tier in live.tiers.values():
        if not tier.api_key_env:
            continue
        model = tier.model or ""
        provider = model.split("/", 1)[0] if "/" in model else "openai"
        provider_envs[provider] = tier.api_key_env
    configure_provider_api_key_envs(provider_envs)

    set_risk_keywords(
        pkg.risk_keywords or None,
        replace=pkg.risk_keywords_replace,
    )

    if pkg.log_path is not None:
        import os

        os.environ["NEUROROUTE_DB"] = str(pkg.log_path)
        from app.logging.store import get_store

        get_store(pkg.log_path, reload=True)

    classifier_raw = pkg.raw.get("classifier_path")
    if classifier_raw:
        clf_path = Path(str(classifier_raw))
        if not clf_path.is_absolute():
            cand = (pkg.path.parent / clf_path).resolve()
            clf_path = cand if cand.exists() else (backend_root() / clf_path).resolve()
        from app.estimator.estimator import load_estimator

        load_estimator(clf_path)

    bandit_raw = pkg.raw.get("bandit")
    if isinstance(bandit_raw, dict) or "bandit" in pkg.raw:
        from app.planner.bandit import BanditConfig, set_bandit_config

        cfg = BanditConfig.from_mapping(
            bandit_raw if isinstance(bandit_raw, dict) else {}
        )
        if cfg.state_path is not None and not cfg.state_path.is_absolute():
            cfg = BanditConfig(
                enabled=cfg.enabled,
                state_path=(pkg.path.parent / cfg.state_path).resolve(),
                cost_weight=cfg.cost_weight,
                cost_ref_usd=cfg.cost_ref_usd,
                epsilon=cfg.epsilon,
                seed=cfg.seed,
            )
        elif cfg.enabled and cfg.state_path is None and pkg.log_path is not None:
            cfg = BanditConfig(
                enabled=cfg.enabled,
                state_path=(pkg.log_path.parent / "bandit_state.json").resolve(),
                cost_weight=cfg.cost_weight,
                cost_ref_usd=cfg.cost_ref_usd,
                epsilon=cfg.epsilon,
                seed=cfg.seed,
            )
        set_bandit_config(cfg)

    from app.confidence.combine import get_confidence_config as _gconf

    return _gconf()
