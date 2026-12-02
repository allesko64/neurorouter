from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any


def _prompt_fingerprint(messages: list[dict[str, Any]]) -> str:

    blob = json.dumps(messages, sort_keys=True, ensure_ascii=False)
    return blob


def cache_key(model: str, messages: list[dict[str, Any]], temperature: float) -> str:
    raw = f"{model}|{temperature}|{_prompt_fingerprint(messages)}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


class DiskCache:
    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def _path(self, key: str) -> Path:
        return self.root / f"{key}.json"

    def get(self, key: str) -> dict[str, Any] | None:
        path = self._path(key)
        if not path.exists():
            return None
        try:
            with path.open(encoding="utf-8") as f:
                return json.load(f)
        except (OSError, json.JSONDecodeError):
            return None

    def set(self, key: str, value: dict[str, Any]) -> None:
        path = self._path(key)
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(value, f, ensure_ascii=False)
        tmp.replace(path)

    def clear(self) -> None:
        for path in self.root.glob("*.json"):
            path.unlink(missing_ok=True)
