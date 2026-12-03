from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

DEFAULT_POLICY_PATH = Path(__file__).resolve().parents[2] / "config" / "policy.yaml"


@dataclass(frozen=True)
class Thresholds:
    medium: float = 0.25
    hard: float = 0.70
    uncertain_low: float = 0.40
    uncertain_high: float = 0.60
    budget_scale: float = 0.50


@dataclass(frozen=True)
class Rule:
    name: str
    priority: int
    match: dict[str, Any]
    route: int | str


@dataclass(frozen=True)
class Policy:
    thresholds: Thresholds
    rules: list[Rule] = field(default_factory=list)

    def sorted_rules(self) -> list[Rule]:
        return sorted(self.rules, key=lambda r: r.priority, reverse=True)


def _parse_thresholds(raw: dict[str, Any] | None) -> Thresholds:
    data = raw or {}
    return Thresholds(
        medium=float(data.get("medium", 0.25)),
        hard=float(data.get("hard", 0.70)),
        uncertain_low=float(data.get("uncertain_low", 0.40)),
        uncertain_high=float(data.get("uncertain_high", 0.60)),
        budget_scale=float(data.get("budget_scale", 0.50)),
    )


def _parse_rule(raw: dict[str, Any]) -> Rule:
    route_raw = raw["route"]
    if isinstance(route_raw, str) and route_raw.strip().lower() == "up":
        route: int | str = "up"
    else:
        route = int(route_raw)
    return Rule(
        name=str(raw["name"]),
        priority=int(raw["priority"]),
        match=dict(raw.get("match") or {}),
        route=route,
    )


def load_policy_from_mapping(raw: dict[str, Any]) -> Policy:
    rules = [_parse_rule(item) for item in (raw.get("rules") or [])]
    if not rules:
        raise ValueError("policy has no rules")
    return Policy(thresholds=_parse_thresholds(raw.get("thresholds")), rules=rules)


def load_policy(path: str | Path | None = None) -> Policy:
    policy_path = Path(path) if path else DEFAULT_POLICY_PATH
    with policy_path.open(encoding="utf-8") as f:
        raw = yaml.safe_load(f) or {}
    try:
        return load_policy_from_mapping(raw)
    except ValueError as exc:
        raise ValueError(f"policy has no rules: {policy_path}") from exc


_POLICY: Policy | None = None


def set_policy(policy: Policy) -> None:
    global _POLICY
    _POLICY = policy


def get_policy(path: str | Path | None = None, *, reload: bool = False) -> Policy:
    global _POLICY
    if _POLICY is None or reload or path is not None:
        _POLICY = load_policy(path)
    return _POLICY


def effective_thresholds(
    thresholds: Thresholds, compute_budget: float
) -> tuple[float, float]:
    budget = max(0.0, min(1.0, float(compute_budget)))
    lift = (1.0 - budget) * float(thresholds.budget_scale)
    medium = float(thresholds.medium) + lift
    hard = float(thresholds.hard) + lift
    return medium, hard
