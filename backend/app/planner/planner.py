from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from app.estimator.signals import EstimatorError, Signals
from app.planner.policy import (
    Policy,
    Rule,
    effective_thresholds,
    get_policy,
    load_policy,
)
from app.planner.routes import (
    ROUTE_LARGE,
    RouteGraph,
    bump_route,
    build_graph,
)


@dataclass
class RouteDecision:
    route: int
    rule: str
    reason: str
    signals: Signals | None
    compute_budget: float
    latency_budget: float | None
    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    fail_safe: bool = False
    matched_signals: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        if self.signals is not None:
            data["signals"] = self.signals.to_dict()
        return data


def _clamp_budget(value: float) -> float:
    return max(0.0, min(1.0, float(value)))


def _context(
    signals: Signals,
    policy: Policy,
    compute_budget: float,
) -> dict[str, Any]:
    medium_t, hard_t = effective_thresholds(policy.thresholds, compute_budget)
    difficulty = float(signals.difficulty)
    uncertain = (
        policy.thresholds.uncertain_low
        <= difficulty
        <= policy.thresholds.uncertain_high
    )
    return {
        "difficulty": difficulty,
        "risk": int(signals.risk),
        "sensitive_data": int(signals.sensitive_data),
        "domain": signals.domain,
        "length": int(signals.length),
        "uncertain": bool(uncertain),
        "medium_threshold": float(medium_t),
        "hard_threshold": float(hard_t),
        "compute_budget": float(compute_budget),
    }


def _rule_matches(rule: Rule, ctx: dict[str, Any]) -> bool:
    match = rule.match or {}
    if not match:
        return True

    if "risk_eq" in match and int(ctx["risk"]) != int(match["risk_eq"]):
        return False
    if "uncertain" in match:
        want = bool(match["uncertain"])
        if bool(ctx["uncertain"]) != want:
            return False
    if "difficulty_gte" in match:
        key = str(match["difficulty_gte"])
        if key == "hard":
            threshold = float(ctx["hard_threshold"])
        elif key == "medium":
            threshold = float(ctx["medium_threshold"])
        else:
            threshold = float(key)
        if float(ctx["difficulty"]) < threshold:
            return False
    if "difficulty_lt" in match:
        if float(ctx["difficulty"]) >= float(match["difficulty_lt"]):
            return False
    return True


def _explain(rule: Rule, ctx: dict[str, Any]) -> tuple[str, dict[str, Any]]:
    bits = {
        "difficulty": round(float(ctx["difficulty"]), 4),
        "risk": int(ctx["risk"]),
        "uncertain": bool(ctx["uncertain"]),
        "medium_threshold": round(float(ctx["medium_threshold"]), 4),
        "hard_threshold": round(float(ctx["hard_threshold"]), 4),
        "compute_budget": round(float(ctx["compute_budget"]), 4),
    }
    reason = (
        f"matched rule '{rule.name}' (priority {rule.priority}); "
        f"difficulty={bits['difficulty']}, risk={bits['risk']}, "
        f"uncertain={bits['uncertain']}, "
        f"budget={bits['compute_budget']}, "
        f"thresholds(medium={bits['medium_threshold']}, hard={bits['hard_threshold']})"
    )
    return reason, bits


def _select_rule(
    policy: Policy,
    ctx: dict[str, Any],
    *,
    skip: set[str] | None = None,
) -> Rule:
    skip = skip or set()
    for rule in policy.sorted_rules():
        if rule.name in skip:
            continue
        if _rule_matches(rule, ctx):
            return rule
    raise RuntimeError("no policy rule matched")


def _base_route_ignoring_uncertain(
    policy: Policy,
    ctx: dict[str, Any],
) -> int:
    base_rule = _select_rule(policy, ctx, skip={"uncertain"})
    if base_rule.route == "up":
        return 1
    return int(base_rule.route)


def _resolve_route(
    rule: Rule,
    policy: Policy,
    ctx: dict[str, Any],
) -> tuple[int, dict[str, Any]]:
    """Resolve route for a matched rule.

    Returns ``(route, bandit_meta)``. Bandit meta is empty unless the uncertain
    rule fired and the optional bandit was consulted.
    """
    if rule.route == "up" or rule.name == "uncertain":
        base_route = _base_route_ignoring_uncertain(policy, ctx)
        # Default table behaviour (bandit off): always one step up.
        from app.planner.bandit import bandit_enabled, choose_uncertain_route

        if rule.name == "uncertain" and bandit_enabled():
            chosen, menu, mode = choose_uncertain_route(base_route)
            return chosen, {
                "bandit": True,
                "bandit_mode": mode,
                "bandit_base_route": base_route,
                "bandit_arms": menu,
                "bandit_selected": chosen,
            }
        return bump_route(base_route, 1), {
            "bandit": False,
            "bandit_mode": "bandit_off",
            "bandit_base_route": base_route,
            "bandit_arms": [base_route, bump_route(base_route, 1)],
            "bandit_selected": bump_route(base_route, 1),
        }
    return int(rule.route), {"bandit": False}


def _decision_from_rule(
    rule: Rule,
    route: int,
    signals: Signals | None,
    ctx: dict[str, Any],
    *,
    compute_budget: float,
    latency_budget: float | None,
    fail_safe: bool = False,
    bandit_meta: dict[str, Any] | None = None,
) -> RouteDecision:
    reason, matched = _explain(rule, ctx)
    meta = dict(bandit_meta or {})
    if meta:
        matched = {**matched, **meta}
        if meta.get("bandit"):
            reason = (
                f"{reason}; bandit chose route {meta.get('bandit_selected')} "
                f"from arms {meta.get('bandit_arms')} "
                f"(base={meta.get('bandit_base_route')})"
            )
    risk = int(ctx.get("risk", 0))
    graph: RouteGraph = build_graph(route, risk=risk)
    return RouteDecision(
        route=int(route),
        rule=rule.name,
        reason=reason,
        signals=signals,
        compute_budget=float(compute_budget),
        latency_budget=latency_budget,
        nodes=[n.to_dict() for n in graph.nodes],
        edges=[e.to_dict() for e in graph.edges],
        fail_safe=fail_safe,
        matched_signals=matched,
    )


def plan(
    signals: Signals,
    *,
    compute_budget: float = 1.0,
    latency_budget: float | None = None,
    policy: Policy | None = None,
    policy_path: str | Path | None = None,
) -> RouteDecision:
    compute_budget = _clamp_budget(compute_budget)
    if latency_budget is not None:
        latency_budget = max(0.0, float(latency_budget))

    try:
        signals.validate()
    except EstimatorError:
        return fail_safe_decision(
            signals=signals,
            compute_budget=compute_budget,
            latency_budget=latency_budget,
            detail="missing or invalid signal",
        )

    active = policy or (
        load_policy(policy_path) if policy_path is not None else get_policy()
    )
    ctx = _context(signals, active, compute_budget)

    if signals.error:
        ctx = {**ctx, "risk": 1}
        rule = _select_rule(active, ctx)
        route, bandit_meta = _resolve_route(rule, active, ctx)
        # Risk / fail-safe always wins over the bandit.
        route = ROUTE_LARGE
        bandit_meta = {**bandit_meta, "bandit": False, "bandit_mode": "risk_floor"}
        decision = _decision_from_rule(
            rule,
            route,
            signals,
            ctx,
            compute_budget=compute_budget,
            latency_budget=latency_budget,
            fail_safe=True,
            bandit_meta=bandit_meta,
        )
        decision.reason = (
            f"fail-safe: signals.error set ({signals.error}); " + decision.reason
        )
        return decision

    rule = _select_rule(active, ctx)
    route, bandit_meta = _resolve_route(rule, active, ctx)

    # Risk floor sits above the bandit: never under-route a risk-flagged prompt.
    if int(signals.risk) == 1:
        route = ROUTE_LARGE
        if rule.name != "risk":
            rule = _select_rule(active, {**ctx, "risk": 1})
        bandit_meta = {
            **bandit_meta,
            "bandit": False,
            "bandit_mode": "risk_floor",
            "bandit_selected": ROUTE_LARGE,
        }

    return _decision_from_rule(
        rule,
        route,
        signals,
        ctx,
        compute_budget=compute_budget,
        latency_budget=latency_budget,
        fail_safe=False,
        bandit_meta=bandit_meta,
    )


def fail_safe_decision(
    *,
    signals: Signals | None = None,
    compute_budget: float = 1.0,
    latency_budget: float | None = None,
    detail: str = "estimator failure",
) -> RouteDecision:
    compute_budget = _clamp_budget(compute_budget)
    risk = 1
    if signals is not None:
        try:
            risk = int(signals.risk) or 1
        except Exception:
            risk = 1
    graph = build_graph(ROUTE_LARGE, risk=risk)
    reason = (
        f"fail-safe: {detail}; forced route {ROUTE_LARGE} "
        f"(never route down on errors or missing signals)"
    )
    return RouteDecision(
        route=ROUTE_LARGE,
        rule="fail_safe",
        reason=reason,
        signals=signals,
        compute_budget=compute_budget,
        latency_budget=latency_budget,
        nodes=[n.to_dict() for n in graph.nodes],
        edges=[e.to_dict() for e in graph.edges],
        fail_safe=True,
        matched_signals={"detail": detail, "risk": risk},
    )


def route_only(
    prompt: str,
    budget: float = 1.0,
    *,
    latency_budget: float | None = None,
    policy: Policy | None = None,
    policy_path: str | Path | None = None,
    estimate_fn: Any | None = None,
) -> RouteDecision:
    from app.estimator.estimator import estimate as default_estimate

    estimator = estimate_fn or default_estimate
    try:
        signals = estimator(prompt)
    except Exception as exc:
        return fail_safe_decision(
            signals=None,
            compute_budget=budget,
            latency_budget=latency_budget,
            detail=f"estimator error: {exc}",
        )

    return plan(
        signals,
        compute_budget=budget,
        latency_budget=latency_budget,
        policy=policy,
        policy_path=policy_path,
    )


def route_only_timed(prompt: str, budget: float = 1.0, **kwargs: Any) -> tuple[RouteDecision, float]:
    t0 = time.perf_counter()
    decision = route_only(prompt, budget, **kwargs)
    return decision, (time.perf_counter() - t0) * 1000
