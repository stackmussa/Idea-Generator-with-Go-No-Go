"""Gateway startup and dependency health, independent of workflow implementation."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from shared.api import configure_api, error_response
from services.gateway.middleware import RequestLimits
from services.gateway.routes import router
from services.gateway.workflows import router as workflow_router
from services.gateway.niches import router as niche_router


def create_app(
    profile_url: str | None = None,
    transport: httpx.AsyncBaseTransport | None = None,
    *,
    rate_limit: int | None = None,
    orchestrator_url: str | None = None,
    orchestrator_transport: httpx.AsyncBaseTransport | None = None,
    niche_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    """Create a gateway with a bounded internal HTTP client; never follow redirects."""
    upstream = profile_url or os.environ.get("PROFILE_SERVICE_URL") or "http://profile:8000"
    url = httpx.URL(upstream)
    if url.scheme not in {"http", "https"} or not url.host or url.userinfo:
        raise ValueError("PROFILE_SERVICE_URL must be an HTTP service URL without credentials")
    if url.query or url.fragment or url.path not in {"", "/"}:
        raise ValueError("PROFILE_SERVICE_URL must contain only a service origin")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            base_url=upstream, timeout=3.0, follow_redirects=False, transport=transport
        ) as client:
            app.state.profile_client = client
            async with httpx.AsyncClient(
                base_url=orchestrator_url
                or os.environ.get("ORCHESTRATOR_SERVICE_URL")
                or "http://orchestrator:8000",
                timeout=3,
                follow_redirects=False,
                transport=orchestrator_transport,
                trust_env=False,
            ) as workflow_client:
                app.state.orchestrator_client = workflow_client
                async with httpx.AsyncClient(
                    base_url=os.getenv("NICHE_SERVICE_URL", "http://niche-analyst:8000"),
                    timeout=20,
                    follow_redirects=False,
                    trust_env=False,
                    transport=niche_transport,
                ) as niche_client:
                    app.state.niche_client = niche_client
                    yield

    app = FastAPI(title="Idea Generator Gateway", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        RequestLimits, limit=rate_limit or int(os.getenv("GATEWAY_REQUESTS_PER_MINUTE", "120"))
    )
    configure_api(app)
    app.include_router(router)
    app.include_router(workflow_router)
    app.include_router(niche_router)

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok", "service": "gateway"}

    @app.get("/ready")
    async def ready(request: Request) -> JSONResponse:
        client: httpx.AsyncClient = request.app.state.profile_client
        try:
            response = await client.get("/ready")
            if response.status_code == 200:
                return JSONResponse({"status": "ready", "service": "gateway"})
        except httpx.HTTPError:
            pass
        return error_response(
            request, 503, "dependency_unavailable", "Profile service is not ready"
        )

    return app


app = create_app()
