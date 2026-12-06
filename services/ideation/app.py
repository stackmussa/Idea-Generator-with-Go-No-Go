"""M8: bounded Ideator → Gap Analyst → Skeptic, using one shared M10 instance."""

import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pydantic import Field

from shared.api import configure_api, error_response
from shared.agentops import ModelAttempt, ModelUsageFailure
from shared.contracts import Contract
from shared.decision import Candidate, ModelContext, ModelTask, ModelTaskResult, Objection


class IdeasInput(Contract):
    context: ModelContext
    candidates: int = Field(default=2, ge=1, le=3)


class IdeasResult(Contract):
    candidates: list[Candidate]
    objections: list[Objection]
    discarded: list[str]
    rounds: int
    candidate_objections: dict[str, list[Objection]] = Field(default_factory=dict)
    model_attempts: list[ModelAttempt] = Field(default_factory=list)


async def brainstorm(body: IdeasInput, client: httpx.AsyncClient) -> IdeasResult:
    candidates: list[Candidate] = []
    objections = []
    discarded = []
    rounds = 0
    scoped: dict[str, list[Objection]] = {}
    model_attempts: list[ModelAttempt] = []
    allowed = {e.evidence_id: e for e in body.context.evidence if not e.synthetic}
    if not allowed:
        return IdeasResult(
            candidates=[],
            objections=[],
            discarded=["No real gap evidence supports generation."],
            rounds=0,
        )

    async def task(name: str, candidate: Candidate | None, round_number: int) -> ModelTaskResult:
        request = ModelTask.model_validate(
            {"task": name, "context": body.context, "candidate": candidate, "round": round_number}
        )
        response = await client.post("/generate", json=request.model_dump(mode="json"))
        if response.is_error:
            try:
                model_attempts.extend(ModelAttempt.model_validate(item) for item in
                                      response.json().get("model_attempts", []))
            except ValueError:
                pass
            if model_attempts:
                raise ModelUsageFailure(model_attempts)
            response.raise_for_status()
        response.raise_for_status()
        result = ModelTaskResult.model_validate(response.json())
        model_attempts.extend(result.model_attempts)
        if result.candidate and not set(result.candidate.evidence_ids) <= set(allowed):
            raise ValueError("Generated candidate has ungrounded evidence")
        return result

    for _ in range(body.candidates):
        candidate_checks: list[Objection] = []
        candidate = (await task("ideator", None, 1)).candidate
        if candidate is None:
            raise ValueError("Ideator did not return a candidate")
        for round_number in range(1, 4):
            rounds = max(rounds, round_number)
            refined = (await task("gap_analyst", candidate, round_number)).candidate
            if refined is None:
                raise ValueError("Gap Analyst omitted the candidate")
            candidate = refined
            objection = (await task("skeptic", candidate, round_number)).objection
            if objection is None:
                break
            item = allowed.get(objection.evidence_id)
            supported = bool(
                item
                and len(objection.quote) >= 20
                and objection.quote in item.quote
                and objection.claim in objection.quote
                and any(
                    term in objection.quote.casefold()
                    for term in (
                        "does not",
                        "cannot",
                        "missing",
                        "no support",
                        "not support",
                        "unsafe",
                    )
                )
            )
            if not supported:
                break
            objections.append(objection)
            candidate_checks.append(objection)
            if objection.dimension == "risk" and "unsafe" in objection.quote.casefold():
                discarded.append(
                    f"{candidate.title}: extractive safety objection {objection.evidence_id}"
                )
                candidate = None
                break
        if candidate is not None and not any(
            c.title.casefold() == candidate.title.casefold() for c in candidates
        ):
            candidates.append(candidate)
            scoped[candidate.title] = candidate_checks
    return IdeasResult(
        candidates=candidates,
        objections=objections,
        discarded=discarded,
        rounds=rounds,
        candidate_objections=scoped,
        model_attempts=model_attempts,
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

    app = FastAPI(title="M8 Idea Agents", lifespan=lifespan)
    configure_api(app)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "ideation"}

    @app.get("/ready")
    async def ready(request: Request) -> JSONResponse:
        try:
            response = await request.app.state.scorer.get("/ready")
            if response.status_code == 200:
                return JSONResponse({"status": "ready", "service": "ideation"})
        except httpx.HTTPError:
            pass
        return error_response(
            request, 503, "dependency_unavailable", "Configured local model is not ready"
        )

    @app.post("/discover", response_model=IdeasResult)
    async def discover(body: IdeasInput, request: Request) -> IdeasResult | JSONResponse:
        try:
            return await brainstorm(body, request.app.state.scorer)
        except ModelUsageFailure as error:
            return error_response(request, 503, "dependency_unavailable", "Idea generation failed",
                                  error.attempts)
        except (httpx.HTTPError, ValueError):
            return error_response(request, 503, "dependency_unavailable", "Idea generation failed")

    return app


app = create_app()
