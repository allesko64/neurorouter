"""E5.4 — training / tuning scripts must fail if they touch locked-test ids."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

ROOT = Path(__file__).resolve().parent
SPLIT = ROOT / "split.json"


class LockedTestLeakError(RuntimeError):
    """Raised when a locked-test query_id is read during train/tune."""


def load_locked_ids(split_path: str | Path | None = None) -> set[str]:
    path = Path(split_path) if split_path else SPLIT
    if not path.exists():
        return set()
    data = json.loads(path.read_text(encoding="utf-8"))
    return set(data.get("locked_test_ids") or [])


def assert_not_locked(
    query_ids: Iterable[str],
    *,
    split_path: str | Path | None = None,
    context: str = "training",
) -> None:
    locked = load_locked_ids(split_path)
    if not locked:
        return
    leaked = sorted(set(query_ids) & locked)
    if leaked:
        raise LockedTestLeakError(
            f"{context} attempted to use locked-test query_id(s): {leaked[:5]}"
            + (f" (+{len(leaked) - 5} more)" if len(leaked) > 5 else "")
        )


def filter_train_ids(
    query_ids: Iterable[str],
    *,
    split_path: str | Path | None = None,
) -> list[str]:
    """Return ids that are allowed for training; raise if any locked id is present."""
    ids = list(query_ids)
    assert_not_locked(ids, split_path=split_path)
    return ids
