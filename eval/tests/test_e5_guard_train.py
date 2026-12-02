"""TE5.3 — training path fails if a locked-test id is supplied."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SPLIT = ROOT / "split.json"


def test_train_guard_raises_on_locked_id(monkeypatch: pytest.MonkeyPatch) -> None:
    if not SPLIT.exists():
        pytest.skip("no split")
    locked = json.loads(SPLIT.read_text(encoding="utf-8"))["locked_test_ids"][0]

    import sys

    backend = ROOT.parent / "backend"
    if str(backend) not in sys.path:
        sys.path.insert(0, str(backend))
    if str(ROOT.parent) not in sys.path:
        sys.path.insert(0, str(ROOT.parent))

    from app.estimator import train as train_mod
    from eval.guard import LockedTestLeakError

    with pytest.raises(LockedTestLeakError):
        train_mod._assert_no_locked_test_ids([locked])
