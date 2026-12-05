import os
import asyncio
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from typing import Annotated
from uuid import UUID

import httpx
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import Field

from services.orchestrator.product import ProductDependencies, ProductRuntime, service_origins
from shared.api import configure_api, error_response
from shared.contracts import Contract
from shared.decision import ProductRun, Step5Request
from services.scorer.provider import (
    MODEL, MODEL_CONTRACT, PARAMETERS, Q8_ARCHITECTURE, Q8_DIGEST, Q8_QUANTIZATION,
    Q8_SIZE, Q8_TAG, REVISION,
)
from services.scorer.ollama import TRIAL


class Answer(Contract):
    text: Annotated[str, Field(min_length=8, max_length=2000)]


def create_product_app(dependencies: ProductDependencies | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with AsyncExitStack() as stack:
            deps = dependencies
            if deps is None:
                token = os.getenv("WORKFLOW_SERVICE_TOKEN", "")
                if len(token) < 32:
                    raise ValueError(
                        "Configure a dedicated WORKFLOW_SERVICE_TOKEN of at least 32 characters"
                    )
                clients = {}
                for name, origin in service_origins().items():
                    url = httpx.URL(origin)
                    if (
                        url.scheme not in {"http", "https"}
                        or not url.host
                        or url.userinfo
                        or url.query
                        or url.fragment
                        or url.path not in {"", "/"}
                    ):
                        raise ValueError("Internal service URLs must be credential-free origins")
                    clients[name] = await stack.enter_async_context(
                        httpx.AsyncClient(
                            base_url=origin,
                            # Six real CPU-bound scores are serialized by M9;
                            # their combined duration can exceed 300 seconds.
                            # Keep this below the 600-second workflow budget.
                            timeout=480 if name == "validation" else 300 if name == "ideation" else 30,
                            follow_redirects=False,
                            trust_env=False,
                            headers={"X-Workflow-Token": token} if name == "profile" else {},
                        )
                    )
                deps = ProductDependencies(clients)
            local = os.getenv("STEP5_MODEL_PROVIDER", "ollama") == "ollama"
            runtime = ProductRuntime(
                deps, capacity=1 if local else 2, discover_candidates=1 if local else 2,
            )
            app.state.runtime = runtime
            app.state.dependencies = deps
            yield
            await runtime.close()

    app = FastAPI(title="M3 Real Discover/Validate", lifespan=lifespan)
    configure_api(app)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "orchestrator", "mode": "step5"}

    @app.get("/ready")
    async def ready(request: Request) -> JSONResponse:
        deps: ProductDependencies = request.app.state.dependencies
        try:
            response = await deps.clients["scorer"].get("/ready")
            response.raise_for_status()
            metadata = response.json()
            if not isinstance(metadata, dict):
                raise ValueError("Invalid model metadata")
            expected = os.getenv("STEP5_MODEL_PROVIDER", "ollama")
            bf16 = (
                metadata.get("provider") == "bf16"
                and metadata.get("quantization") == "none"
                and metadata.get("dtype") == "bfloat16"
                and metadata.get("revision") == REVISION
            )
            digest = metadata.get("digest")
            q8 = (
                metadata.get("provider") == "ollama"
                and metadata.get("tag") == (TRIAL["tag"] if os.getenv("STEP5_MODEL_VARIANT", "base") == "trial" else Q8_TAG)
                and metadata.get("quantization") == Q8_QUANTIZATION
                and metadata.get("dtype") == "int8"
                and digest == (TRIAL["digest"] if os.getenv("STEP5_MODEL_VARIANT", "base") == "trial" else Q8_DIGEST)
                and metadata.get("architecture") == Q8_ARCHITECTURE
                and metadata.get("size_bytes") == (TRIAL["size_bytes"] if os.getenv("STEP5_MODEL_VARIANT", "base") == "trial" else Q8_SIZE)
                and metadata.get("revision") == f"ollama:{digest}"
            )
            if (
                metadata.get("contract") != MODEL_CONTRACT
                or metadata.get("status") != "ready"
                or metadata.get("loaded") is not True
                or metadata.get("fine_tuned") is not (os.getenv("STEP5_MODEL_VARIANT", "base") == "trial")
                or metadata.get("model") != MODEL
                or metadata.get("parameter_count") != PARAMETERS
                or not ((expected == "bf16" and bf16) or (expected == "ollama" and q8))
            ):
                raise ValueError("Required model is not ready")
            async with asyncio.timeout(2):
                checks = await asyncio.gather(
                    *(
                        client.get("/ready")
                        for name, client in deps.clients.items()
                        if name != "scorer"
                    )
                )
            if any(check.status_code != 200 for check in checks):
                raise ValueError("A Step 5 dependency is not ready")
            return JSONResponse({"status": "ready", "mode": "step5", "model": metadata})
        except (httpx.HTTPError, ValueError, TimeoutError):
            return error_response(
                request,
                503,
                "dependency_unavailable",
                "Configured Qwen model is not ready; no silent substitution is enabled",
            )

    @app.post("/runs", response_model=ProductRun, status_code=202)
    async def start(
        body: Step5Request, request: Request, idempotency_key: UUID | None = Header(default=None)
    ) -> ProductRun | JSONResponse:
        runtime: ProductRuntime = request.app.state.runtime
        try:
            return await runtime.start(body, idempotency_key)
        except RuntimeError:
            return error_response(
                request, 503, "dependency_unavailable", "Workflow capacity is full"
            )
        except ValueError:
            return error_response(
                request, 409, "conflict", "Idempotency key conflicts with an earlier request"
            )
        except httpx.HTTPError:
            return error_response(
                request, 503, "dependency_unavailable", "Durable run storage unavailable"
            )

    @app.get("/runs/{run_id}", response_model=ProductRun)
    async def status(run_id: UUID, request: Request, x_user_id: UUID = Header()) -> ProductRun:
        runtime: ProductRuntime = request.app.state.runtime
        run = await runtime.get(run_id, x_user_id)
        if run is None:
            raise HTTPException(404)
        return run

    @app.post("/runs/{run_id}/answer", response_model=ProductRun)
    async def answer(
        run_id: UUID, body: Answer, request: Request, x_user_id: UUID = Header()
    ) -> ProductRun:
        runtime: ProductRuntime = request.app.state.runtime
        try:
            return await runtime.answer(run_id, x_user_id, body.text)
        except RuntimeError:
            raise HTTPException(503) from None
        except ValueError:
            raise HTTPException(409) from None

    @app.post("/runs/{run_id}/cancel", response_model=ProductRun)
    async def cancel(run_id: UUID, request: Request, x_user_id: UUID = Header()) -> ProductRun:
        runtime: ProductRuntime = request.app.state.runtime
        run = await runtime.cancel(run_id, x_user_id)
        if run is None:
            raise HTTPException(404)
        return run

    return app
