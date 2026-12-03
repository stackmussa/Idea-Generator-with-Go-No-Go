"""Authenticated, bounded M6 search facade; no client-selected upstreams."""

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from services.gateway.workflows import profile_for
from shared.api import error_response
from shared.evidence import SearchRequest, SearchResponse

router = APIRouter()


@router.post("/evidence/search", response_model=SearchResponse)
async def search_evidence(body: SearchRequest, request: Request) -> Response:
    profile = await profile_for(request)
    if isinstance(profile, Response):
        return profile
    client: httpx.AsyncClient = request.app.state.knowledge_client
    try:
        upstream = await client.post(
            "/search",
            json=body.model_dump(mode="json"),
            headers={"X-Request-ID": str(request.state.request_id)},
        )
        if upstream.status_code != 200:
            raise ValueError("Search unavailable")
        result = SearchResponse.model_validate(upstream.json())
        if len(result.items) > body.limit:
            raise ValueError("Search response exceeds requested bound")
        return JSONResponse(result.model_dump(mode="json"))
    except (httpx.HTTPError, ValueError):
        return error_response(request, 503, "dependency_unavailable", "Evidence search unavailable")
