"""Authenticated M7 facade; public clients never select an upstream URL."""

import httpx
from fastapi import APIRouter, Request
from starlette.responses import Response, JSONResponse

from services.gateway.workflows import profile_for
from shared.api import error_response
from shared.niches import NicheAnalysis, NicheRequest

router = APIRouter()


@router.post("/niches/analyze", response_model=NicheAnalysis)
async def analyze_niches(body: NicheRequest, request: Request) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.niche_client
    try:
        response = await client.post(
            "/analyze",
            json=body.model_dump(mode="json"),
            headers={"X-Request-ID": str(request.state.request_id)},
        )
        if response.status_code != 200:
            return error_response(
                request, 503, "dependency_unavailable", "Niche analyst unavailable"
            )
        result = NicheAnalysis.model_validate(response.json())
        return JSONResponse(result.model_dump(mode="json"))
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Niche analyst unavailable")
