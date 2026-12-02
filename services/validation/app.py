"""M9: four logical agents, six rubrics, concurrency bounded downstream in M10."""

import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from shared.api import configure_api, error_response
from shared.contracts import Contract, IdeaInput, StudentProfileResponse
from shared.decision import BaseScoreRequest, DecisionInput, EvidenceSnapshot
from shared.scoring import Dimension, DimensionScore
from shared.grounding import select_evidence
from services.validation.features import features, gates


class ValidationInput(Contract):
    idea: IdeaInput
    profile: StudentProfileResponse
    evidence: EvidenceSnapshot


AGENTS: tuple[tuple[Dimension, ...], ...] = (
    ("demand_pain",),
    ("competition", "differentiation"),
    ("feasibility", "learning"),
    ("risk",),
)


async def assess(body: ValidationInput, client: httpx.AsyncClient) -> DecisionInput:
    computed = features(body.idea, body.profile, body.evidence)
    # Keep complete quotations. Never silently clip decisive evidence to fit context.
    chosen = select_evidence(body.evidence.items, body.evidence.cards)

    async def agent(dimensions: tuple[Dimension, ...]) -> list[DimensionScore]:
        results = []
        for dimension in dimensions:
            query = BaseScoreRequest(
                profile=body.profile,
                idea=body.idea,
                evidence=chosen,
                features=computed,
                dimension=dimension,
                rubric_version=f"{dimension}@step5.v1",
            )
            response = await client.post("/score", json=query.model_dump(mode="json"))
            response.raise_for_status()
            value = DimensionScore.model_validate(response.json())
            if (
                value.mock
                or value.dimension != dimension
                or value.rubric_version != query.rubric_version
            ):
                raise ValueError("M10 violated the real scoring contract")
            if not set(value.evidence_ids) <= {e.evidence_id for e in chosen}:
                raise ValueError("M10 returned unsupported citations")
            results.append(value)
        return results

    outputs = await asyncio.gather(*(agent(group) for group in AGENTS))
    scores = [score for output in outputs for score in output]
    return DecisionInput(
        profile=body.profile,
        idea=body.idea,
        evidence=body.evidence,
        gates=gates(body.idea, body.evidence, computed, scores),
        scores=scores,
    )


def create_app(transport: httpx.AsyncBaseTransport | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        async with httpx.AsyncClient(
            base_url=os.getenv("SCORER_SERVICE_URL", "http://scorer:8000"),
            timeout=250,
            follow_redirects=False,
            trust_env=False,
            transport=transport,
        ) as client:
            app.state.scorer = client
            yield

    app = FastAPI(title="M9 Validation Agents", lifespan=lifespan)
    configure_api(app)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "validation-agents"}

    @app.get("/ready")
    async def ready(request: Request) -> JSONResponse:
        try:
            response = await request.app.state.scorer.get("/ready")
            if response.status_code == 200:
                return JSONResponse({"status": "ready", "service": "validation-agents"})
        except httpx.HTTPError:
            pass
        return error_response(
            request, 503, "dependency_unavailable", "Configured local model is not ready"
        )

    @app.post("/assess", response_model=DecisionInput)
    async def validation(body: ValidationInput, request: Request) -> DecisionInput | JSONResponse:
        try:
            return await assess(body, request.app.state.scorer)
        except (httpx.HTTPError, ValueError):
            return error_response(
                request, 503, "dependency_unavailable", "Scoring failed; no scores were fabricated"
            )

    return app


app = create_app()
