"""OpenAI-compatible HTTP server (Phase 16.4+) + feedback (16.7)."""

from __future__ import annotations

import time
import uuid
from pathlib import Path
from typing import Any

from neuroroute.model_id import extract_user_prompt, parse_model_id
from neuroroute.router import NeuroRoute


def _require_fastapi():
    try:
        from fastapi import FastAPI, HTTPException
        from pydantic import BaseModel, Field
    except ImportError as exc:  # pragma: no cover
        raise ImportError(
            "neuroroute serve requires the server extra: "
            "pip install 'neuroroute[server]'"
        ) from exc
    return FastAPI, HTTPException, BaseModel, Field


FastAPI, HTTPException, BaseModel, Field = _require_fastapi()


class ChatMessage(BaseModel):
    role: str
    content: Any = ""


class ChatCompletionRequest(BaseModel):
    model: str = "neuroroute"
    messages: list[ChatMessage] = Field(default_factory=list)
    temperature: float | None = None
    stream: bool = False


class FeedbackRequest(BaseModel):
    request_id: str
    rating: str = Field(..., description="good or bad")
    note: str | None = None


def create_openai_app(
    *,
    router: NeuroRoute | None = None,
    config_path: str | Path | None = None,
) -> Any:
    from neuroroute._compat import ensure_backend_on_path

    ensure_backend_on_path()
    from app.logging.store import get_store, make_record

    active = router
    if active is None:
        if config_path is None:
            raise ValueError("config_path or router is required")
        active = NeuroRoute.from_config(config_path)

    app = FastAPI(
        title="NeuroRoute OpenAI-compatible API",
        version="0.17.0",
        description="Drop-in base_url for the OpenAI SDK — routed by NeuroRoute.",
    )
    app.state.router = active
    log_path = active.log_path
    app.state.store = get_store(log_path, reload=bool(log_path))

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "neuroroute-openai"}

    @app.get("/v1/models")
    async def list_models() -> dict[str, Any]:
        return {
            "object": "list",
            "data": [
                {"id": "neuroroute", "object": "model", "owned_by": "neuroroute"},
                {
                    "id": "neuroroute-budget-0.3",
                    "object": "model",
                    "owned_by": "neuroroute",
                },
                {
                    "id": "neuroroute-budget-0.5",
                    "object": "model",
                    "owned_by": "neuroroute",
                },
            ],
        }

    @app.post("/v1/chat/completions")
    async def chat_completions(payload: ChatCompletionRequest) -> dict[str, Any]:
        if payload.stream:
            raise HTTPException(
                status_code=400,
                detail="stream=true is not supported yet",
            )

        nr: NeuroRoute = app.state.router
        try:
            _mode, budget = parse_model_id(
                payload.model, default_budget=nr.default_budget
            )
            prompt = extract_user_prompt(
                [m.model_dump() for m in payload.messages]
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc

        try:
            result = await nr.arun(prompt, budget=budget)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except Exception as exc:  # pragma: no cover
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        record = make_record(
            text=prompt,
            reason=result.reason or "routed",
            route_chosen=result.route,
            cost_usd=result.cost,
            latency_ms=result.latency_ms,
            confidence=result.confidence,
            rule=result.rule,
            escalations=result.escalations,
            answer=result.answer,
        )
        app.state.store.insert(record)

        created = int(time.time())
        completion_id = f"chatcmpl-{uuid.uuid4().hex[:24]}"
        return {
            "id": completion_id,
            "object": "chat.completion",
            "created": created,
            "model": payload.model,
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": result.answer,
                    },
                    "finish_reason": "stop",
                }
            ],
            "usage": {
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
            },
            "neuroroute": {
                "route": result.route,
                "cost": result.cost,
                "reason": result.reason,
                "confidence": result.confidence,
                "latency_ms": result.latency_ms,
                "budget": budget,
                "rule": result.rule,
                "escalations": result.escalations,
                "request_id": record.id,
            },
        }

    @app.post("/feedback")
    async def post_feedback(payload: FeedbackRequest) -> dict[str, Any]:
        try:
            fb = app.state.store.add_feedback(
                payload.request_id,
                payload.rating,
                note=payload.note,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        bandit_update = None
        record = app.state.store.get(payload.request_id)
        if record is not None:
            from app.planner.bandit import apply_feedback_update

            bandit_update = apply_feedback_update(
                rule=record.rule,
                route_chosen=record.route_chosen,
                cost_usd=float(record.cost_usd or 0.0),
                rating=payload.rating,
                risk=record.risk,
            )
        return {
            "ok": True,
            "feedback": fb.to_dict(),
            "bandit": bandit_update,
        }

    return app
