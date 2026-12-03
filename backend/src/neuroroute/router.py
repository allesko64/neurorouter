"""NeuroRoute public client — Phase 16.2 / 16.3."""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from neuroroute._compat import ensure_backend_on_path
from neuroroute.config import PackageConfig, apply_package_config, load_package_config
from neuroroute.result import RouteResult


@dataclass
class NeuroRoute:
    """Thin facade over the existing estimator / planner / confidence loop."""

    package_config: PackageConfig
    _confidence_config: Any = None

    @classmethod
    def from_config(cls, path: str | Path) -> NeuroRoute:
        ensure_backend_on_path()
        pkg = load_package_config(path)
        conf = apply_package_config(pkg)
        return cls(package_config=pkg, _confidence_config=conf)

    @property
    def default_budget(self) -> float:
        return float(self.package_config.default_budget)

    @property
    def log_path(self) -> Path | None:
        return self.package_config.log_path

    async def arun(
        self,
        prompt: str,
        budget: float | None = None,
        *,
        provider: Any | None = None,
        query_id: str | None = None,
    ) -> RouteResult:
        text = (prompt or "").strip()
        if not text:
            raise ValueError("prompt must be non-empty")

        ensure_backend_on_path()
        from app.confidence.loop import run_with_confidence
        from app.safety.validation import validate_query_text

        cleaned = validate_query_text(text)
        active_budget = (
            self.default_budget if budget is None else float(budget)
        )
        if not 0.0 <= active_budget <= 1.0:
            raise ValueError("budget must be in [0, 1]")

        run = await run_with_confidence(
            cleaned,
            budget=active_budget,
            provider=provider,
            config=self._confidence_config,
            query_id=query_id,
        )
        return RouteResult.from_confidence_run(run)

    def run(
        self,
        prompt: str,
        budget: float | None = None,
        *,
        provider: Any | None = None,
        query_id: str | None = None,
    ) -> RouteResult:
        try:
            asyncio.get_running_loop()
        except RuntimeError:
            return asyncio.run(
                self.arun(
                    prompt,
                    budget,
                    provider=provider,
                    query_id=query_id,
                )
            )
        raise RuntimeError(
            "NeuroRoute.run() cannot be called from a running event loop; "
            "use `await router.arun(...)` instead."
        )
