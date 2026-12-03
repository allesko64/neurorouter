"""Shared query text validation for the HTTP API."""

from __future__ import annotations

import re

MAX_QUERY_LENGTH = 4000
MIN_QUERY_LENGTH = 2

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_SPAM_REPEAT = re.compile(r"(.)\1{80,}", re.DOTALL)


def validate_query_text(value: str) -> str:
    """Normalize and validate user query text. Raises ValueError on bad input."""
    if not isinstance(value, str):
        raise ValueError("text must be a string")

    if len(value) > MAX_QUERY_LENGTH:
        raise ValueError(
            f"text must be at most {MAX_QUERY_LENGTH} characters"
        )

    if _CONTROL_CHARS.search(value):
        raise ValueError("text contains invalid control characters")

    cleaned = value.strip()
    if not cleaned:
        raise ValueError("text must be non-empty")

    if len(cleaned) < MIN_QUERY_LENGTH:
        raise ValueError(
            f"text must be at least {MIN_QUERY_LENGTH} characters"
        )

    if _SPAM_REPEAT.search(cleaned):
        raise ValueError("text looks like spam; please rephrase")

    return cleaned
