"""Make the existing `app.*` brain importable while the package is a facade."""

from __future__ import annotations

import sys
from pathlib import Path

_BACKEND_ROOT = Path(__file__).resolve().parents[2]


def ensure_backend_on_path() -> Path:
    """Insert backend/ so `import app...` works next to the installed package."""
    root = str(_BACKEND_ROOT)
    if root not in sys.path:
        sys.path.insert(0, root)
    return _BACKEND_ROOT


def backend_root() -> Path:
    return _BACKEND_ROOT
