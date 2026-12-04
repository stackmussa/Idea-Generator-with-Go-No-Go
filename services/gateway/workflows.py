"""Thin M1 integration: authenticate through M2, never trust a client owner ID."""

from uuid import UUID
import os

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.responses import Response

from shared.api import error_response
from shared.contracts import StudentProfileResponse
from shared.decision import ProductRun
from shared.workflow import DiscoverRequest, RunAccepted, RunRecord, ValidateRequest, WorkflowInput

router = APIRouter()


async def profile_for(request: Request) -> StudentProfileResponse | Response:
    auth = request.headers.get("Authorization", "")
    if not auth.lower().startswith("bearer "):
        response = error_response(
            request, 401, "authentication_required", "Authentication required"
        )
        response.headers["WWW-Authenticate"] = "Bearer"
        return response
    profile: httpx.AsyncClient = request.app.state.profile_client
    try:
        response_m2 = await profile.get(
            "/profile",
            headers={"Authorization": auth, "X-Request-ID": str(request.state.request_id)},
        )
        if response_m2.status_code in {401, 403, 404}:
            from services.gateway.routes import MESSAGES
            from shared.contracts import ErrorResponse

            error = ErrorResponse.model_validate(response_m2.json())
            response = error_response(
                request, response_m2.status_code, error.error.code, MESSAGES[error.error.code]
            )
            if response_m2.status_code == 401:
                response.headers["WWW-Authenticate"] = "Bearer"
            return response
        if response_m2.status_code != 200:
            return error_response(
                request, 503, "dependency_unavailable", "Profile service unavailable"
            )
        return StudentProfileResponse.model_validate(response_m2.json())
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Profile service unavailable")


async def submit(request: Request, kind: str, body: DiscoverRequest | ValidateRequest) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    if os.getenv("WORKFLOW_MODE", "step2") == "step5":
        from services.gateway.product import start_product
        from shared.decision import Step5Request

        if isinstance(body, ValidateRequest) and body.idea_id is not None:
            profile_client: httpx.AsyncClient = request.app.state.profile_client
            try:
                owned = await profile_client.get(
                    f"/ideas/{body.idea_id}/versions",
                    headers={"Authorization": request.headers.get("Authorization", "")},
                )
                if owned.status_code == 404:
                    return error_response(request, 404, "not_found", "Idea not found")
                owned.raise_for_status()
            except httpx.HTTPError:
                return error_response(
                    request, 503, "dependency_unavailable", "Idea ownership could not be verified"
                )

        return await start_product(
            request,
            Step5Request(
                kind="validate" if isinstance(body, ValidateRequest) else "discover",
                profile=profile,
                idea=body.idea.model_copy(update={"source": "own"})
                if isinstance(body, ValidateRequest)
                else None,
                idea_id=body.idea_id if isinstance(body, ValidateRequest) else None,
                query=body.niche or "" if isinstance(body, DiscoverRequest) else "",
            ),
        )
    idea = body.idea if isinstance(body, ValidateRequest) else None
    query = (
        (idea.title + " " + idea.text)[:500]
        if idea
        else body.niche
        if isinstance(body, DiscoverRequest) and body.niche
        else " ".join(profile.interests)[:500] or "study"
    )
    data = WorkflowInput.model_validate(
        {"kind": kind, "profile": profile, "query": query, "idea": idea}
    )
    client: httpx.AsyncClient = request.app.state.orchestrator_client
    try:
        upstream = await client.post(
            "/runs",
            json=data.model_dump(mode="json"),
            headers={"X-Request-ID": str(request.state.request_id)},
        )
        if upstream.status_code != 202:
            return error_response(
                request, 503, "dependency_unavailable", "Workflow runtime unavailable"
            )
        run = RunAccepted.model_validate(upstream.json())
        return JSONResponse(run.model_dump(mode="json"), status_code=202)
    except (httpx.HTTPError, ValueError):
        return error_response(
            request, 503, "dependency_unavailable", "Workflow runtime unavailable"
        )


@router.post("/discover", response_model=RunAccepted, status_code=202)
async def discover(body: DiscoverRequest, request: Request) -> Response:
    return await submit(request, "discover", body)


@router.post("/validate", response_model=RunAccepted, status_code=202)
async def validate(body: ValidateRequest, request: Request) -> Response:
    return await submit(request, "validate", body)


@router.get("/runs/{run_id}", response_model=RunRecord | ProductRun)
async def status(run_id: UUID, request: Request) -> Response:
    if os.getenv("WORKFLOW_MODE", "step2") == "step5":
        from services.gateway.product import owned_run

        return await owned_run(request, run_id)
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.orchestrator_client
    try:
        upstream = await client.get(
            f"/runs/{run_id}",
            headers={
                "X-User-ID": str(profile.user_id),
                "X-Request-ID": str(request.state.request_id),
            },
        )
        if upstream.status_code == 404:
            return error_response(request, 404, "not_found", "Run not found")
        if upstream.status_code != 200:
            return error_response(request, 503, "dependency_unavailable", "Run storage unavailable")
        run = RunRecord.model_validate(upstream.json())
        if run.user_id != profile.user_id or run.run_id != run_id:
            return error_response(request, 502, "dependency_unavailable", "Invalid run response")
        return JSONResponse(run.model_dump(mode="json"))
    except (httpx.HTTPError, ValueError):
        return error_response(
            request, 503, "dependency_unavailable", "Workflow runtime unavailable"
        )
