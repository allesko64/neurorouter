from __future__ import annotations

import asyncio

from app.confidence.provider import LiveAnswerProvider
from app.planner.routes import ROUTE_SMALL
from app.safety.prompts import SECURITY_SYSTEM_PROMPT


def test_live_provider_sends_system_guardrails():
    captured: list[list[dict]] = []

    async def fake_call(tier, messages, **kwargs):
        captured.append(messages)

        class R:
            text = "ok"
            cost_usd = 0.0
            latency_ms = 1.0
            tokens_in = 1
            tokens_out = 1
            model_name = "fake"
            error = None

        return R()

    provider = LiveAnswerProvider(call_model=fake_call)
    asyncio.run(
        provider.sample("Capital of France?", route=ROUTE_SMALL, sample_index=0)
    )

    assert len(captured) == 1
    messages = captured[0]
    assert messages[0]["role"] == "system"
    assert messages[0]["content"] == SECURITY_SYSTEM_PROMPT
    assert messages[1] == {"role": "user", "content": "Capital of France?"}
