"""neuroroute — installable AI model router core (Phase 16).

Framework-free by design: importing this package must not import FastAPI.
"""

from __future__ import annotations

from neuroroute.result import RouteResult
from neuroroute.router import NeuroRoute

__all__ = ["NeuroRoute", "RouteResult", "__version__"]

__version__ = "0.17.0"
