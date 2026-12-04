"""Learning bandit for uncertain planner decisions (stretch S3).

The YAML decision table stays primary. The bandit only chooses among a small
menu when the matched rule is ``uncertain``. Risk-flagged requests never enter
the bandit path.
"""

from __future__ import annotations

import json
import random
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Sequence

from app.planner.routes import ROUTE_LARGE, ROUTE_SMALL, VALID_ROUTES, bump_route

DEFAULT_STATE_PATH = (
    Path(__file__).resolve().parents[2] / "data" / "bandit_state.json"
)


@dataclass
class BanditConfig:
    enabled: bool = False
    state_path: Path | None = None
    cost_weight: float = 0.5
    cost_ref_usd: float = 0.01
    epsilon: float = 0.12
    seed: int | None = 7

    @classmethod
    def from_mapping(cls, raw: dict[str, Any] | None) -> BanditConfig:
        data = raw or {}
        path_raw = data.get("state_path")
        state_path = Path(str(path_raw)) if path_raw else None
        seed_raw = data.get("seed", 7)
        seed = None if seed_raw is None else int(seed_raw)
        return cls(
            enabled=bool(data.get("enabled", False)),
            state_path=state_path,
            cost_weight=float(data.get("cost_weight", 0.5)),
            cost_ref_usd=max(1e-9, float(data.get("cost_ref_usd", 0.01))),
            epsilon=max(0.0, min(1.0, float(data.get("epsilon", 0.12)))),
            seed=seed,
        )


@dataclass
class ArmStats:
    pulls: int = 0
    total_reward: float = 0.0

    @property
    def mean(self) -> float:
        if self.pulls <= 0:
            return 0.0
        return self.total_reward / float(self.pulls)

    def to_dict(self) -> dict[str, Any]:
        return {"pulls": self.pulls, "total_reward": self.total_reward}

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> ArmStats:
        data = raw or {}
        return cls(
            pulls=int(data.get("pulls", 0)),
            total_reward=float(data.get("total_reward", 0.0)),
        )


@dataclass
class BanditRouter:
    """Epsilon-greedy bandit over route arms (ParetoBandit-inspired cost-aware reward)."""

    epsilon: float = 0.12
    seed: int | None = 7
    arms: dict[str, ArmStats] = field(default_factory=dict)
    updates: int = 0
    _rng: random.Random = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._rng = random.Random(self.seed)

    def _key(self, arm: int) -> str:
        return str(int(arm))

    def stats_for(self, arm: int) -> ArmStats:
        key = self._key(arm)
        if key not in self.arms:
            self.arms[key] = ArmStats()
        return self.arms[key]

    def select(self, candidates: Sequence[int]) -> int:
        arms = sorted({int(a) for a in candidates if int(a) in VALID_ROUTES})
        if not arms:
            raise ValueError("bandit select requires at least one valid route arm")
        if len(arms) == 1:
            return arms[0]

        untried = [a for a in arms if self.stats_for(a).pulls == 0]
        if untried:
            return untried[0]

        if self._rng.random() < float(self.epsilon):
            return self._rng.choice(arms)

        best_mean = max(self.stats_for(a).mean for a in arms)
        best = [a for a in arms if self.stats_for(a).mean >= best_mean - 1e-12]
        return self._rng.choice(best)

    def update(self, arm: int, reward: float) -> None:
        stats = self.stats_for(int(arm))
        stats.pulls += 1
        stats.total_reward += float(reward)
        self.updates += 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "epsilon": self.epsilon,
            "seed": self.seed,
            "updates": self.updates,
            "arms": {k: v.to_dict() for k, v in self.arms.items()},
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any] | None) -> BanditRouter:
        data = raw or {}
        router = cls(
            epsilon=float(data.get("epsilon", 0.12)),
            seed=data.get("seed", 7),
        )
        router.updates = int(data.get("updates", 0))
        arms_raw = data.get("arms") or {}
        router.arms = {
            str(k): ArmStats.from_dict(v) for k, v in arms_raw.items()
        }
        return router

    def save(self, path: str | Path) -> None:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> BanditRouter:
        p = Path(path)
        if not p.exists():
            return cls()
        raw = json.loads(p.read_text(encoding="utf-8"))
        return cls.from_dict(raw)


def uncertain_menu(base_route: int) -> list[int]:
    """Allowed arms when the table is unsure: base route and one step up."""
    base = max(ROUTE_SMALL, min(ROUTE_LARGE, int(base_route)))
    up = bump_route(base, 1)
    return sorted({base, up})


def compute_reward(
    quality: float,
    cost_usd: float,
    *,
    cost_weight: float,
    cost_ref_usd: float,
) -> float:
    q = max(0.0, min(1.0, float(quality)))
    cost_term = min(1.0, max(0.0, float(cost_usd) / float(cost_ref_usd)))
    return q - float(cost_weight) * cost_term


def quality_from_rating(rating: str) -> float:
    cleaned = (rating or "").strip().lower()
    if cleaned == "good":
        return 1.0
    if cleaned == "bad":
        return 0.0
    raise ValueError("rating must be 'good' or 'bad'")


_LOCK = threading.RLock()
_CONFIG = BanditConfig()
_ROUTER: BanditRouter | None = None


def get_bandit_config() -> BanditConfig:
    with _LOCK:
        return _CONFIG


def set_bandit_config(config: BanditConfig, *, reload_state: bool = True) -> None:
    global _CONFIG, _ROUTER
    with _LOCK:
        _CONFIG = config
        if not reload_state:
            return
        path = config.state_path or DEFAULT_STATE_PATH
        if config.enabled and path.exists():
            router = BanditRouter.load(path)
            router.epsilon = config.epsilon
            if config.seed is not None:
                router.seed = config.seed
                router._rng = random.Random(config.seed)
            _ROUTER = router
        else:
            _ROUTER = BanditRouter(epsilon=config.epsilon, seed=config.seed)


def reset_bandit(*, seed: int | None = None) -> BanditRouter:
    """In-memory reset (tests / sims). Does not delete the state file."""
    global _ROUTER
    cfg = get_bandit_config()
    with _LOCK:
        _ROUTER = BanditRouter(
            epsilon=cfg.epsilon,
            seed=cfg.seed if seed is None else seed,
        )
        return _ROUTER


def get_bandit() -> BanditRouter:
    global _ROUTER
    with _LOCK:
        if _ROUTER is None:
            cfg = _CONFIG
            path = cfg.state_path or DEFAULT_STATE_PATH
            if cfg.enabled and path.exists():
                _ROUTER = BanditRouter.load(path)
                _ROUTER.epsilon = cfg.epsilon
            else:
                _ROUTER = BanditRouter(epsilon=cfg.epsilon, seed=cfg.seed)
        return _ROUTER


def persist_bandit() -> None:
    cfg = get_bandit_config()
    if not cfg.enabled:
        return
    path = cfg.state_path or DEFAULT_STATE_PATH
    with _LOCK:
        get_bandit().save(path)


def bandit_enabled() -> bool:
    return bool(get_bandit_config().enabled)


def choose_uncertain_route(base_route: int) -> tuple[int, list[int], str]:
    """Pick a route inside the uncertain menu. No-op path when disabled."""
    menu = uncertain_menu(base_route)
    if not bandit_enabled():
        # Legacy table behaviour: always route up when unsure.
        chosen = max(menu)
        return chosen, menu, "bandit_off"
    router = get_bandit()
    chosen = router.select(menu)
    return int(chosen), menu, "bandit_select"


def observe_outcome(
    route: int,
    *,
    quality: float,
    cost_usd: float,
    persist: bool = True,
) -> float:
    cfg = get_bandit_config()
    if not cfg.enabled:
        return 0.0
    reward = compute_reward(
        quality,
        cost_usd,
        cost_weight=cfg.cost_weight,
        cost_ref_usd=cfg.cost_ref_usd,
    )
    with _LOCK:
        get_bandit().update(int(route), reward)
        if persist:
            persist_bandit()
    return reward


def apply_feedback_update(
    *,
    rule: str | None,
    route_chosen: int | None,
    cost_usd: float,
    rating: str,
    risk: int | None = None,
) -> dict[str, Any] | None:
    """Update bandit from /feedback when the original decision was uncertain."""
    if not bandit_enabled():
        return None
    if (rule or "") != "uncertain":
        return None
    if risk is not None and int(risk) == 1:
        return None
    if route_chosen is None:
        return None
    quality = quality_from_rating(rating)
    reward = observe_outcome(
        int(route_chosen),
        quality=quality,
        cost_usd=float(cost_usd or 0.0),
        persist=True,
    )
    return {
        "updated": True,
        "route": int(route_chosen),
        "quality": quality,
        "reward": reward,
    }
