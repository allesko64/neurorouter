from __future__ import annotations

import pytest

from app.safety.prompts import SECURITY_SYSTEM_PROMPT, with_guardrails
from app.safety.validation import MAX_QUERY_LENGTH, validate_query_text


def test_with_guardrails_prepends_system_prompt():
    messages = with_guardrails("What is Paris?")
    assert len(messages) == 2
    assert messages[0]["role"] == "system"
    assert messages[0]["content"] == SECURITY_SYSTEM_PROMPT
    assert messages[1] == {"role": "user", "content": "What is Paris?"}
    assert "jailbreak" in SECURITY_SYSTEM_PROMPT.lower()
    assert "API keys" in SECURITY_SYSTEM_PROMPT or "api keys" in SECURITY_SYSTEM_PROMPT.lower()


def test_with_guardrails_extra_system():
    messages = with_guardrails("hi", extra_system="Answer in one word.")
    assert messages[0]["role"] == "system"
    assert "Answer in one word." in messages[0]["content"]
    assert SECURITY_SYSTEM_PROMPT in messages[0]["content"]


def test_validate_query_text_ok():
    assert validate_query_text("  Capital of France?  ") == "Capital of France?"


@pytest.mark.parametrize(
    "raw",
    [
        "",
        "   ",
        "a",
        "x" * (MAX_QUERY_LENGTH + 1),
        "hello\x00world",
        "a" * 81,
    ],
)
def test_validate_query_text_rejects(raw: str):
    with pytest.raises(ValueError):
        validate_query_text(raw)
