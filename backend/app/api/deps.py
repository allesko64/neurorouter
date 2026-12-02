from __future__ import annotations

from typing import Any

from app.confidence.provider import AnswerProvider
from app.logging.store import RequestStore, get_store

# Overridable in tests via FastAPI dependency_overrides / app.state
_PROVIDER: AnswerProvider | None = None


def get_request_store() -> RequestStore:
    return get_store()


def get_answer_provider() -> AnswerProvider | None:
    return _PROVIDER


def set_answer_provider(provider: AnswerProvider | None) -> None:
    global _PROVIDER
    _PROVIDER = provider


def get_app_state_provider(request: Any) -> AnswerProvider | None:
    return getattr(request.app.state, "provider", None) or _PROVIDER
