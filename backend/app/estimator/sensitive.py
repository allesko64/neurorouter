from __future__ import annotations

import re
from dataclasses import dataclass

_CARD_RE = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_AADHAAR_RE = re.compile(r"\b\d{4}\s\d{4}\s\d{4}\b")
_PASSPORT_RE = re.compile(r"\b[A-Z]{1,2}\d{7}\b")


def _luhn_ok(digits: str) -> bool:
    if not digits.isdigit() or not (13 <= len(digits) <= 19):
        return False
    total = 0
    reverse = digits[::-1]
    for i, ch in enumerate(reverse):
        n = int(ch)
        if i % 2 == 1:
            n *= 2
            if n > 9:
                n -= 9
        total += n
    return total % 10 == 0


@dataclass
class SensitiveResult:
    sensitive_data: int
    masked_text: str
    matches: list[str]


def detect_and_mask(text: str) -> SensitiveResult:
    if text is None:
        raise ValueError("text is None")
    raw = str(text)
    matches: list[str] = []
    masked = raw

    def _mask_span(match: re.Match[str], kind: str) -> str:
        val = match.group(0)
        matches.append(f"{kind}:{val}")
        return f"[{kind}_REDACTED]"

    def repl_card(m: re.Match[str]) -> str:
        digits = re.sub(r"\D", "", m.group(0))
        if _luhn_ok(digits):
            return _mask_span(m, "CARD")
        return m.group(0)

    masked = _CARD_RE.sub(repl_card, masked)

    def repl_ssn(m: re.Match[str]) -> str:
        return _mask_span(m, "SSN")

    masked = _SSN_RE.sub(repl_ssn, masked)
    masked = _AADHAAR_RE.sub(lambda m: _mask_span(m, "ID"), masked)
    masked = _PASSPORT_RE.sub(lambda m: _mask_span(m, "PASSPORT"), masked)

    return SensitiveResult(
        sensitive_data=1 if matches else 0,
        masked_text=masked,
        matches=matches,
    )
