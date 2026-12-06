"""Step 5 public actions authenticate through M2; no browser-supplied gate facts."""

from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import Field

from services.gateway.routes import forward
from services.gateway.workflows import profile_for
from shared.api import error_response
from shared.contracts import Contract, IdeaInput, IdeaVersionResponse
from shared.decision import EvaluatedIdea, ProductRun, Step5Request
from shared.critic import ChallengeRequest, ChallengeResult
from shared.agentops import (EvaluationHistoryReport, MetricReport, TraceReport,
                             evaluation_history, metrics, report)
from shared.workflow import RunAccepted

router = APIRouter()


class WhatIfRequest(Contract):
    baseline_version: Annotated[int, Field(ge=1)]
    text: Annotated[str, Field(min_length=8, max_length=10000)]


class AnswerRequest(Contract):
    text: Annotated[str, Field(min_length=8, max_length=2000)]


class ApprovalRequest(Contract):
    approval_id: UUID


async def start_product(request: Request, body: Step5Request) -> Response:
    client: httpx.AsyncClient = request.app.state.orchestrator_client
    headers = {"X-Request-ID": str(request.state.request_id)}
    if key := request.headers.get("Idempotency-Key"):
        try:
            headers["Idempotency-Key"] = str(UUID(key))
        except ValueError:
            return error_response(request, 422, "validation_error", "Invalid idempotency key")
    try:
        response = await client.post("/runs", json=body.model_dump(mode="json"), headers=headers)
        if response.status_code == 409:
            return error_response(request, 409, "conflict", "Request conflicts with an earlier run")
        if response.status_code not in {200, 202}:
            return error_response(
                request, 503, "dependency_unavailable", "Workflow could not start"
            )
        run = ProductRun.model_validate(response.json())
        if run.user_id != body.profile.user_id:
            raise ValueError("Owner mismatch")
        return JSONResponse(RunAccepted(run_id=run.run_id).model_dump(mode="json"), status_code=202)
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Workflow could not start")


async def owned_run(
    request: Request, run_id: UUID, action: str = "", data: dict[str, object] | None = None
) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.orchestrator_client
    try:
        response = await client.request(
            "POST" if action else "GET",
            f"/runs/{run_id}{action}",
            json=data,
            headers={
                "X-User-ID": str(profile.user_id),
                "X-Request-ID": str(request.state.request_id),
            },
        )
        if response.status_code in {404, 409}:
            return error_response(
                request,
                response.status_code,
                "not_found" if response.status_code == 404 else "conflict",
                "Run/action unavailable",
            )
        response.raise_for_status()
        run = ProductRun.model_validate(response.json())
        if run.user_id != profile.user_id or run.run_id != run_id:
            raise ValueError("Run owner mismatch")
        return JSONResponse(run.model_dump(mode="json"))
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Workflow is unavailable")


@router.get("/workflows/ready")
async def readiness(request: Request) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.orchestrator_client
    try:
        response = await client.get("/ready")
        if response.status_code == 200:
            status = response.json()
            if (
                isinstance(status, dict)
                and status.get("mode") == "step5"
                and status.get("status") == "ready"
                and isinstance(model := status.get("model"), dict)
                and model.get("contract") == "scorer-model.v1"
                and model.get("loaded") is True
            ):
                return JSONResponse(status)
    except (httpx.HTTPError, ValueError):
        pass
    return error_response(
        request,
        503,
        "dependency_unavailable",
        "Configured Qwen model is offline or Step 5 is not enabled",
    )


@router.post("/runs/{run_id}/answer", response_model=ProductRun)
async def answer(run_id: UUID, body: AnswerRequest, request: Request) -> Response:
    return await owned_run(request, run_id, "/answer", body.model_dump())


@router.post("/runs/{run_id}/cancel", response_model=ProductRun)
async def cancel(run_id: UUID, request: Request) -> Response:
    return await owned_run(request, run_id, "/cancel")


@router.post("/runs/{run_id}/approve", response_model=ProductRun)
async def approve(run_id: UUID, body: ApprovalRequest, request: Request) -> Response:
    return await owned_run(request, run_id, "/approve", body.model_dump(mode="json"))


@router.post("/runs/{run_id}/decline", response_model=ProductRun)
async def decline(run_id: UUID, body: ApprovalRequest, request: Request) -> Response:
    return await owned_run(request, run_id, "/decline", body.model_dump(mode="json"))


@router.post("/runs/{run_id}/challenge", response_model=ChallengeResult)
async def challenge(run_id: UUID, body: ChallengeRequest, request: Request) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.orchestrator_client
    try:
        response = await client.post(
            f"/runs/{run_id}/challenge", json=body.model_dump(mode="json"),
            headers={"X-User-ID": str(profile.user_id),
                     "X-Request-ID": str(request.state.request_id)},
            timeout=15,
        )
        if response.status_code in {404, 409}:
            return error_response(request, response.status_code,
                                  "not_found" if response.status_code == 404 else "conflict",
                                  "Run or challenge unavailable")
        response.raise_for_status()
        result = ChallengeResult.model_validate(response.json())
        if (result.run_id != run_id or result.challenge_id != body.challenge_id
                or result.idea_id != body.idea_id or result.version != body.version):
            raise ValueError("Challenge provenance mismatch")
        return JSONResponse(result.model_dump(mode="json"))
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Critic unavailable")


@router.get("/runs/{run_id}/events")
async def events(
    run_id: UUID, request: Request, after: Annotated[int, Query(ge=0)] = 0
) -> Response:
    response = await owned_run(request, run_id)
    if response.status_code != 200:
        return response
    run = ProductRun.model_validate_json(response.body)
    return JSONResponse(
        {
            "run_id": str(run_id),
            "events": [e.model_dump() for e in run.events if e.sequence > after],
            "terminal": run.status in {"completed", "failed", "cancelled"},
        }
    )


@router.get("/runs/{run_id}/trace", response_model=TraceReport)
async def trace(run_id: UUID, request: Request) -> Response:
    response = await owned_run(request, run_id)
    if response.status_code != 200:
        return response
    return JSONResponse(report(ProductRun.model_validate_json(response.body)).model_dump(mode="json"))


@router.get("/runs/{run_id}/metrics", response_model=MetricReport)
async def run_metrics(run_id: UUID, request: Request) -> Response:
    response = await owned_run(request, run_id)
    if response.status_code != 200:
        return response
    return JSONResponse(metrics(ProductRun.model_validate_json(response.body)).model_dump(mode="json"))


@router.get("/evaluations", response_model=list[EvaluatedIdea])
async def history(request: Request, limit: Annotated[int, Query(ge=1, le=100)] = 20) -> Response:
    return await forward(
        request, "GET", "/evaluations", EvaluatedIdea, many=True, params={"limit": limit}
    )


@router.get("/metrics/evaluation", response_model=EvaluationHistoryReport)
async def evaluation_metrics(request: Request) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.profile_client
    try:
        result = await client.get("/evaluations", params={"limit": 100},
                                  headers={"Authorization": request.headers.get("Authorization", "")})
        result.raise_for_status()
        return JSONResponse(evaluation_history(result.json()).model_dump(mode="json"))
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Evaluation history unavailable")


@router.get("/ideas/{idea_id}/evaluations", response_model=list[EvaluatedIdea])
async def idea_history(idea_id: UUID, request: Request) -> Response:
    return await forward(request, "GET", f"/ideas/{idea_id}/evaluations", EvaluatedIdea, many=True)


@router.post("/ideas/{idea_id}/whatif", response_model=RunAccepted, status_code=202)
async def whatif(idea_id: UUID, body: WhatIfRequest, request: Request) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.profile_client
    headers = {"Authorization": request.headers.get("Authorization", "")}
    try:
        response = await client.get(f"/ideas/{idea_id}/versions", headers=headers)
        if response.status_code == 404:
            return error_response(request, 404, "not_found", "Idea not found")
        response.raise_for_status()
        versions = [IdeaVersionResponse.model_validate(item) for item in response.json()]
        if not versions or versions[-1].version != body.baseline_version:
            return error_response(
                request, 409, "conflict", "The idea changed; review its latest version first"
            )
        # Get title from the owned stored evaluation; never accept a client score/owner.
        evaluations = await client.get(f"/ideas/{idea_id}/evaluations", headers=headers)
        evaluations.raise_for_status()
        results = [EvaluatedIdea.model_validate(item) for item in evaluations.json()]
        if not results:
            return error_response(
                request, 409, "conflict", "Evaluate the idea before applying a what-if"
            )
        return await start_product(
            request,
            Step5Request(
                kind="whatif",
                profile=profile,
                idea=IdeaInput(title=results[-1].title, text=body.text),
                idea_id=idea_id,
                baseline_version=body.baseline_version,
            ),
        )
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Idea history is unavailable")


@router.get("/compare")
async def compare(request: Request, first: UUID, second: UUID) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.profile_client
    results = []
    try:
        for idea_id in (first, second):
            response = await client.get(
                f"/ideas/{idea_id}/evaluations",
                headers={"Authorization": request.headers.get("Authorization", "")},
            )
            if response.status_code == 404:
                return error_response(request, 404, "not_found", "Idea not found")
            response.raise_for_status()
            values = [EvaluatedIdea.model_validate(item) for item in response.json()]
            if not values:
                return error_response(
                    request, 409, "conflict", "Both ideas need a stored evaluation"
                )
            results.append(values[-1])
        return JSONResponse(
            {
                "first": results[0].model_dump(mode="json"),
                "second": results[1].model_dump(mode="json"),
                "compatible_configuration": (
                    results[0].decision.versions["configuration_sha256"]
                    == results[1].decision.versions["configuration_sha256"]
                    and {(s.dimension, s.model, s.rubric_version) for s in results[0].snapshot.scores}
                    == {(s.dimension, s.model, s.rubric_version) for s in results[1].snapshot.scores}
                ),
            }
        )
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Comparison unavailable")
