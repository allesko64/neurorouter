from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import ValidationError

from app.api.deps import get_answer_provider, get_request_store, set_answer_provider
from app.api.schemas import (
    BenchmarkRunRequest,
    FeedbackRequest,
    FeedbackResponse,
    HealthResponse,
    RouteRequest,
    RouteResponse,
)
from app.api.service import (
    handle_route,
    iter_route_events,
    load_benchmark_results,
    run_demo_benchmark,
)
from app.logging import compute_metrics, set_store
from app.logging.store import RequestStore, get_store


def _repo_root() -> Path:
    return Path(__file__).resolve().parents[3]


def _default_cors_origins() -> list[str]:
    raw = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://127.0.0.1:3000",
    )
    return [o.strip() for o in raw.split(",") if o.strip()]


def _backend_root() -> Path:
    return Path(__file__).resolve().parents[2]


def _load_bandit_for_api() -> None:
    """Load stretch-S3 bandit settings for the website/demo API.

    Reads ``bandit:`` from ``config/neuroroute.yaml`` (or ``NEUROROUTE_CONFIG``).
    ``NEUROROUTE_BANDIT_ENABLED=true|false`` overrides the YAML flag so Render
    can flip it without a rebuild.
    """
    import yaml

    from app.planner.bandit import BanditConfig, set_bandit_config

    cfg_path = Path(
        os.getenv("NEUROROUTE_CONFIG")
        or (_backend_root() / "config" / "neuroroute.yaml")
    )
    raw: dict[str, Any] = {}
    if cfg_path.exists():
        with cfg_path.open(encoding="utf-8") as f:
            loaded = yaml.safe_load(f) or {}
        if isinstance(loaded, dict):
            raw = loaded

    bandit_raw = raw.get("bandit") if isinstance(raw.get("bandit"), dict) else {}
    cfg = BanditConfig.from_mapping(bandit_raw)

    env_flag = os.getenv("NEUROROUTE_BANDIT_ENABLED")
    if env_flag is not None and env_flag.strip() != "":
        cfg = BanditConfig(
            enabled=env_flag.strip().lower() in {"1", "true", "yes", "on"},
            state_path=cfg.state_path,
            cost_weight=cfg.cost_weight,
            cost_ref_usd=cfg.cost_ref_usd,
            epsilon=cfg.epsilon,
            seed=cfg.seed,
        )

    if cfg.state_path is not None and not cfg.state_path.is_absolute():
        cfg = BanditConfig(
            enabled=cfg.enabled,
            state_path=(_backend_root() / cfg.state_path).resolve(),
            cost_weight=cfg.cost_weight,
            cost_ref_usd=cfg.cost_ref_usd,
            epsilon=cfg.epsilon,
            seed=cfg.seed,
        )
    elif cfg.enabled and cfg.state_path is None:
        cfg = BanditConfig(
            enabled=cfg.enabled,
            state_path=(_backend_root() / "data" / "bandit_state.json").resolve(),
            cost_weight=cfg.cost_weight,
            cost_ref_usd=cfg.cost_ref_usd,
            epsilon=cfg.epsilon,
            seed=cfg.seed,
        )

    set_bandit_config(cfg)


@asynccontextmanager
async def lifespan(app: FastAPI):
    load_dotenv(_repo_root() / ".env")
    db_path = os.getenv("NEUROROUTE_DB")
    store = RequestStore(db_path) if db_path else get_store()
    set_store(store)
    app.state.store = store
    try:
        _load_bandit_for_api()
    except Exception:
        # Bandit is optional stretch — never block the demo API on bad config.
        from app.planner.bandit import BanditConfig, set_bandit_config

        set_bandit_config(BanditConfig(enabled=False))
    yield
    set_answer_provider(None)
    try:
        store.close()
    except Exception:
        pass
    set_store(None)


def create_app(*, provider: Any | None = None) -> FastAPI:
    app = FastAPI(
        title="NeuroRoute",
        version="0.12.0",
        description="Traffic controller for AI models",
        lifespan=lifespan,
    )
    app.state.provider = provider
    if provider is not None:
        set_answer_provider(provider)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=_default_cors_origins(),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[
            "x-neuroroute-route",
            "x-neuroroute-cost",
            "x-neuroroute-reason",
        ],
    )

    @app.get("/health", response_model=HealthResponse)
    async def health() -> HealthResponse:
        return HealthResponse()

    @app.post("/route", response_model=RouteResponse)
    async def post_route(
        body: RouteRequest,
        request: Request,
        store: RequestStore = Depends(get_request_store),
    ) -> RouteResponse:
        provider = getattr(request.app.state, "provider", None) or get_answer_provider()
        payload = await handle_route(
            body.text,
            body.budget,
            store=store,
            provider=provider,
        )
        return RouteResponse(**payload)

    @app.post("/feedback", response_model=FeedbackResponse)
    async def post_feedback(
        body: FeedbackRequest,
        store: RequestStore = Depends(get_request_store),
    ) -> FeedbackResponse:
        try:
            fb = store.add_feedback(
                body.request_id, body.rating, note=body.note
            )
        except KeyError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
        record = store.get(body.request_id)
        if record is not None:
            from app.planner.bandit import apply_feedback_update

            apply_feedback_update(
                rule=record.rule,
                route_chosen=record.route_chosen,
                cost_usd=float(record.cost_usd or 0.0),
                rating=body.rating,
                risk=record.risk,
            )
        return FeedbackResponse(feedback=fb.to_dict())

    @app.websocket("/route/stream")
    async def ws_route_stream(websocket: WebSocket) -> None:
        await websocket.accept()
        store: RequestStore = websocket.app.state.store
        provider = getattr(websocket.app.state, "provider", None) or get_answer_provider()
        try:
            raw = await websocket.receive_json()
            try:
                body = RouteRequest.model_validate(raw)
            except ValidationError as exc:
                await websocket.send_json(
                    {
                        "type": "error",
                        "detail": "validation_error",
                        "errors": exc.errors(),
                    }
                )
                await websocket.close(code=1003)
                return

            async for event in iter_route_events(
                body.text,
                body.budget,
                store=store,
                provider=provider,
            ):
                await websocket.send_json(event)
        except WebSocketDisconnect:
            return
        except Exception as exc:  # noqa: BLE001
            try:
                await websocket.send_json({"type": "error", "detail": str(exc)})
            except Exception:
                pass
        finally:
            try:
                await websocket.close()
            except Exception:
                pass

    @app.post("/route/stream")
    async def sse_route_stream(
        body: RouteRequest,
        request: Request,
        store: RequestStore = Depends(get_request_store),
    ) -> StreamingResponse:
        provider = getattr(request.app.state, "provider", None) or get_answer_provider()

        async def event_gen():
            async for event in iter_route_events(
                body.text,
                body.budget,
                store=store,
                provider=provider,
            ):
                yield f"data: {json.dumps(event)}\n\n"

        return StreamingResponse(event_gen(), media_type="text/event-stream")

    @app.get("/metrics")
    async def metrics(store: RequestStore = Depends(get_request_store)) -> dict[str, Any]:
        return compute_metrics(store).to_dict()

    @app.get("/benchmark/results")
    async def benchmark_results() -> dict[str, Any]:
        try:
            return load_benchmark_results()
        except FileNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

    @app.post("/benchmark/run")
    async def benchmark_run(body: BenchmarkRunRequest) -> StreamingResponse:
        async def event_gen():
            q: asyncio.Queue[dict[str, Any] | None] = asyncio.Queue()

            async def emit_live(payload: dict[str, Any]) -> None:
                await q.put(payload)

            async def runner() -> None:
                try:
                    await run_demo_benchmark(
                        n=body.n,
                        budget=body.budget,
                        threshold=body.threshold,
                        emit=emit_live,
                    )
                except Exception as exc:  # noqa: BLE001
                    await q.put({"type": "error", "detail": str(exc)})
                finally:
                    await q.put(None)

            task = asyncio.create_task(runner())
            try:
                while True:
                    item = await q.get()
                    if item is None:
                        break
                    yield f"data: {json.dumps(item)}\n\n"
            finally:
                await task

        return StreamingResponse(event_gen(), media_type="text/event-stream")

    return app


app = create_app()
