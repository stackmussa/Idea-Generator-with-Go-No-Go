import os
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from uuid import UUID

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError

from services.orchestrator.runtime import Dependencies, HttpDependencies, Runtime
from services.orchestrator.store import RedisRuns, RunStore
from shared.api import configure_api, error_response
from shared.workflow import RunAccepted, RunRecord, WorkflowInput


def create_app(
    store: RunStore | None = None,
    dependencies: Dependencies | None = None,
    timeout: float | None = None,
) -> FastAPI:
    if os.getenv("WORKFLOW_MODE", "step2") == "step5":
        from services.orchestrator.product_app import create_product_app

        return create_product_app()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        runs = store or RedisRuns(os.getenv("REDIS_URL", "redis://redis:6379/0"))
        async with AsyncExitStack() as stack:
            deps = dependencies
            if deps is None:
                clients = [
                    await stack.enter_async_context(
                        httpx.AsyncClient(
                            base_url=os.getenv(name, default),
                            timeout=3,
                            follow_redirects=False,
                            trust_env=False,
                        )
                    )
                    for name, default in [
                        ("TOOL_SERVICE_URL", "http://tool-layer:8000"),
                        ("KNOWLEDGE_SERVICE_URL", "http://knowledge-base:8000"),
                        ("SCORER_SERVICE_URL", "http://scorer:8000"),
                    ]
                ]
                deps = HttpDependencies(*clients)
            bound = timeout or float(os.getenv("WORKFLOW_TIMEOUT_SECONDS", "12"))
            if not 0 < bound <= 60:
                raise ValueError("Workflow timeout must be between zero and 60 seconds")
            runtime = Runtime(runs, deps, bound)
            app.state.runtime = runtime
            app.state.runs = runs
            try:
                yield
            finally:
                await runtime.close()
                if store is None:
                    await runs.close()

    app = FastAPI(title="M3 Step 2 Orchestrator", version="0.1.0", lifespan=lifespan)
    configure_api(app)

    @app.exception_handler(RedisError)
    async def unavailable(request: Request, exc: RedisError) -> JSONResponse:
        return error_response(request, 503, "dependency_unavailable", "Run storage is not ready")

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "orchestrator"}

    @app.get("/ready")
    async def ready(request: Request) -> dict[str, str]:
        runs: RunStore = request.app.state.runs
        await runs.ping()
        return {"status": "ready", "service": "orchestrator"}

    @app.post("/runs", response_model=RunAccepted, status_code=202)
    async def start(body: WorkflowInput, request: Request) -> RunAccepted:
        runtime: Runtime = request.app.state.runtime
        try:
            run = await runtime.submit(body)
        except RuntimeError:
            raise HTTPException(503) from None
        return RunAccepted(run_id=run.run_id)

    @app.get("/runs/{run_id}", response_model=RunRecord)
    async def status(run_id: UUID, request: Request, x_user_id: UUID = Header()) -> RunRecord:
        runtime: Runtime = request.app.state.runtime
        run = await runtime.get(run_id)
        if run is None or run.user_id != x_user_id:
            raise HTTPException(404)
        return run

    return app


app = create_app()
