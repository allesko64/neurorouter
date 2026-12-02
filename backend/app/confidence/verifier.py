from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass
from typing import Any, Awaitable, Callable


@dataclass
class VerifierResult:
    score: float
    reason: str
    raw_text: str = ""
    parsed: bool = True
    retries: int = 0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


_JSON_RE = re.compile(r"\{[\s\S]*\}")


def _clamp01(value: Any) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return 0.0
    return max(0.0, min(1.0, v))


def extract_json_object(text: str) -> dict[str, Any] | None:
    if text is None:
        return None
    raw = str(text).strip()
    if not raw:
        return None
    candidates = [raw]
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw, re.IGNORECASE)
    if fence:
        candidates.insert(0, fence.group(1).strip())
    match = _JSON_RE.search(raw)
    if match:
        candidates.append(match.group(0))
    for cand in candidates:
        try:
            data = json.loads(cand)
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            repaired = _repair_json(cand)
            if repaired is not None:
                return repaired
    return None


def _repair_json(text: str) -> dict[str, Any] | None:
    t = text.strip()
    t = t.replace("'", '"')
    t = re.sub(r",\s*}", "}", t)
    t = re.sub(r",\s*]", "]", t)
    if "score" in t and "{" not in t:
        score_m = re.search(r"score\s*[:=]\s*([0-9]*\.?[0-9]+)", t, re.I)
        reason_m = re.search(r"reason\s*[:=]\s*\"?([^\"]+)\"?", t, re.I)
        if score_m:
            return {
                "score": float(score_m.group(1)),
                "reason": (reason_m.group(1).strip() if reason_m else "repaired"),
            }
    try:
        data = json.loads(t)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        return None
    return None


def parse_verifier_payload(text: str) -> VerifierResult:
    data = extract_json_object(text)
    if not data:
        score_m = re.search(r"\b([01](?:\.\d+)?|\.\d+)\b", str(text or ""))
        score = _clamp01(score_m.group(1)) if score_m else 0.0
        return VerifierResult(
            score=score,
            reason="unparsed verifier output",
            raw_text=str(text or ""),
            parsed=False,
        )
    score = _clamp01(data.get("score", data.get("confidence", 0.0)))
    reason = str(data.get("reason") or data.get("explanation") or "").strip()
    if not reason:
        reason = "no reason provided"
    return VerifierResult(
        score=score,
        reason=reason,
        raw_text=str(text or ""),
        parsed=True,
    )


def build_verifier_prompt(question: str, answer: str) -> str:
    return (
        "You are a strict answer verifier. Score whether the answer correctly "
        "addresses the question.\n"
        "Return ONLY JSON with keys score (0 to 1 number) and reason (short string).\n"
        f"Question: {question}\n"
        f"Answer: {answer}\n"
        'Example: {"score": 0.8, "reason": "matches the known fact"}'
    )


async def verify_answer(
    question: str,
    answer: str,
    *,
    call_model: Callable[..., Awaitable[Any]],
    retries: int = 2,
    tier: str = "verifier",
) -> VerifierResult:
    messages = [{"role": "user", "content": build_verifier_prompt(question, answer)}]
    last = VerifierResult(score=0.0, reason="verifier failed", parsed=False)
    attempts = max(0, int(retries)) + 1
    for i in range(attempts):
        result = await call_model(tier, messages, temperature=0.0, use_cache=False)
        text = getattr(result, "text", None)
        if text is None and isinstance(result, dict):
            text = result.get("text", "")
        err = getattr(result, "error", None) if not isinstance(result, dict) else result.get("error")
        if err and not text:
            last = VerifierResult(
                score=0.0,
                reason=f"verifier error: {err}",
                raw_text="",
                parsed=False,
                retries=i,
            )
            continue
        parsed = parse_verifier_payload(str(text or ""))
        parsed.retries = i
        if parsed.parsed:
            return parsed
        last = parsed
        messages = [
            {
                "role": "user",
                "content": (
                    build_verifier_prompt(question, answer)
                    + "\nYour previous reply was not valid JSON. "
                    'Reply with only: {"score": <0-1>, "reason": "<short>"}'
                ),
            }
        ]
    return last
