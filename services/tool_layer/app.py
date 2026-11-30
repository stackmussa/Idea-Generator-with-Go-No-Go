import os
import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request

from services.tool_layer.service import Fetcher, Settings
from shared.api import configure_api
from shared.tool_contracts import FetchRequest, FetchResponse


def create_app(
    settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    config = settings or Settings(
        mode=os.getenv("TOOL_MODE", "mock"),
        domains=tuple(
            d.strip() for d in os.getenv("TOOL_ALLOWED_DOMAINS", "example.com").split(",")
        ),
        timeout=float(os.getenv("TOOL_TIMEOUT_SECONDS", "3")),
        per_minute=int(os.getenv("TOOL_REQUESTS_PER_MINUTE", "10")),
        domain_limits=tuple(json.loads(os.getenv("TOOL_DOMAIN_LIMITS", "{}")).items()),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            timeout=config.timeout, trust_env=False, transport=transport, follow_redirects=False
        ) as client:
            app.state.fetcher = Fetcher(config, client)
            yield

    app = FastAPI(title="M5 Tool Layer", version="0.1.0", lifespan=lifespan)
    configure_api(app)

    @app.get("/health")
    @app.get("/ready")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "tool-layer", "mode": config.mode}

    @app.post("/fetch", response_model=FetchResponse)
    async def fetch(body: FetchRequest, request: Request) -> FetchResponse:
        fetcher: Fetcher = request.app.state.fetcher
        return await fetcher.fetch(body)

    return app


app = create_app()
