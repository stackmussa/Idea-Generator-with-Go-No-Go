"""Only explicit M2 routes are forwarded; there is no arbitrary HTTP proxy."""

from typing import Annotated
from uuid import UUID

import httpx
from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import JSONResponse

from shared.api import error_response
from shared.contracts import (
    Contract,
    ErrorResponse,
    IdeaInput,
    IdeaResponse,
    IdeaVersionInput,
    IdeaVersionResponse,
    LoginRequest,
    RegistrationRequest,
    SessionResponse,
    StudentProfileInput,
    StudentProfileResponse,
    UserResponse,
)

router = APIRouter()
MESSAGES = {
    "validation_error": "Invalid request",
    "authentication_required": "Authentication required",
    "invalid_credentials": "Invalid email or password",
    "forbidden": "Access denied",
    "not_found": "Resource not found",
    "conflict": "Resource already exists",
    "dependency_unavailable": "Required service is not ready",
    "http_error": "Request failed",
    "internal_error": "An unexpected error occurred",
    "request_too_large": "Request is too large",
    "rate_limited": "Too many requests",
}


async def forward(
    request: Request,
    method: str,
    path: str,
    model: type[Contract] | None,
    status: int = 200,
    data: dict[str, object] | None = None,
    *,
    many: bool = False,
    params: dict[str, int] | None = None,
) -> Response:
    client: httpx.AsyncClient = request.app.state.profile_client
    headers = {"X-Request-ID": str(request.state.request_id)}
    if authorization := request.headers.get("Authorization"):
        headers["Authorization"] = authorization
    try:
        upstream = await client.request(method, path, json=data, headers=headers, params=params)
    except httpx.HTTPError:
        return error_response(
            request, 503, "dependency_unavailable", "Profile service is not ready"
        )
    try:
        if upstream.status_code == status:
            if status == 204:
                return Response(status_code=204)
            assert model is not None
            raw = upstream.json()
            payload: object
            if many:
                if not isinstance(raw, list):
                    raise ValueError("Expected a collection")
                payload = [model.model_validate(value).model_dump(mode="json") for value in raw]
            else:
                payload = model.model_validate(raw).model_dump(mode="json")
            response = JSONResponse(payload, status_code=status)
            if upstream.headers.get("X-Cache") in {"HIT", "MISS"}:
                response.headers["X-Cache"] = upstream.headers["X-Cache"]
            return response
        if upstream.status_code in {400, 401, 403, 404, 409, 413, 422, 429, 503}:
            failure = ErrorResponse.model_validate(upstream.json())
            response = error_response(
                request, upstream.status_code, failure.error.code, MESSAGES[failure.error.code]
            )
            if upstream.status_code == 401:
                response.headers["WWW-Authenticate"] = "Bearer"
            if upstream.status_code == 429:
                response.headers["Retry-After"] = "60"
            return response
    except ValueError:
        pass
    return error_response(
        request, 502, "dependency_unavailable", "Invalid profile service response"
    )


@router.post("/auth/register", response_model=UserResponse, status_code=201)
async def register(data: RegistrationRequest, request: Request) -> Response:
    payload = data.model_dump(mode="json")
    payload["password"] = data.password.get_secret_value()
    return await forward(request, "POST", "/auth/register", UserResponse, 201, payload)


@router.post("/auth/login", response_model=SessionResponse)
async def login(data: LoginRequest, request: Request) -> Response:
    payload = data.model_dump(mode="json")
    payload["password"] = data.password.get_secret_value()
    return await forward(request, "POST", "/auth/login", SessionResponse, data=payload)


@router.post("/auth/logout", status_code=204)
async def logout(request: Request) -> Response:
    return await forward(request, "POST", "/auth/logout", None, 204)


@router.get("/profile", response_model=StudentProfileResponse)
async def profile(request: Request) -> Response:
    return await forward(request, "GET", "/profile", StudentProfileResponse)


@router.put("/profile", response_model=StudentProfileResponse)
async def put_profile(data: StudentProfileInput, request: Request) -> Response:
    return await forward(request, "PUT", "/profile", StudentProfileResponse, data=data.model_dump())


@router.post("/ideas", response_model=IdeaResponse, status_code=201)
async def create_idea(data: IdeaInput, request: Request) -> Response:
    return await forward(request, "POST", "/ideas", IdeaResponse, 201, data.model_dump())


@router.get("/ideas", response_model=list[IdeaResponse])
async def ideas(
    request: Request,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Response:
    return await forward(
        request, "GET", "/ideas", IdeaResponse, many=True, params={"limit": limit, "offset": offset}
    )


@router.get("/ideas/{idea_id}/versions", response_model=list[IdeaVersionResponse])
async def versions(idea_id: UUID, request: Request) -> Response:
    return await forward(
        request, "GET", f"/ideas/{idea_id}/versions", IdeaVersionResponse, many=True
    )


@router.post("/ideas/{idea_id}/versions", response_model=IdeaVersionResponse, status_code=201)
async def add_version(idea_id: UUID, data: IdeaVersionInput, request: Request) -> Response:
    return await forward(
        request, "POST", f"/ideas/{idea_id}/versions", IdeaVersionResponse, 201, data.model_dump()
    )
