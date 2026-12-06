"""Reusable HTTP error conventions for M1 and M2; no business logic."""

from uuid import UUID, uuid4

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.middleware.base import RequestResponseEndpoint
from starlette.responses import Response

from shared.contracts import ErrorCode, ErrorDetail, ErrorResponse
from shared.agentops import ModelAttempt


def error_response(request: Request, status: int, code: ErrorCode, message: str,
                   model_attempts: list[ModelAttempt] | None = None) -> JSONResponse:
    request_id = getattr(request.state, "request_id", uuid4())
    body = ErrorResponse(error=ErrorDetail(code=code, message=message), request_id=request_id)
    payload = body.model_dump(mode="json")
    if model_attempts is not None:
        payload["model_attempts"] = [item.model_dump(mode="json") for item in model_attempts]
    return JSONResponse(
        status_code=status,
        content=payload,
        headers={"X-Request-ID": str(request_id), "Cache-Control": "no-store"},
    )


def configure_api(app: FastAPI) -> None:
    """Install before routes: document and emit one safe error contract."""

    for status in (401, 403, 404, 409, 413, 422, 429, 500, 502, 503):
        app.router.responses[status] = {"model": ErrorResponse}

    @app.middleware("http")
    async def request_context(request: Request, call_next: RequestResponseEndpoint) -> Response:
        incoming = request.headers.get("X-Request-ID", "")
        try:
            request.state.request_id = UUID(incoming)
        except ValueError:
            request.state.request_id = uuid4()
        response = await call_next(request)
        response.headers["X-Request-ID"] = str(request.state.request_id)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def invalid_input(request: Request, exc: RequestValidationError) -> JSONResponse:
        return error_response(request, 422, "validation_error", "Invalid request")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        mapping: dict[int, tuple[ErrorCode, str]] = {
            401: ("authentication_required", "Authentication required"),
            403: ("forbidden", "Access denied"),
            404: ("not_found", "Resource not found"),
            409: ("conflict", "Resource already exists"),
            413: ("request_too_large", "Request is too large"),
            429: ("rate_limited", "Too many requests"),
            503: ("dependency_unavailable", "Required service is not ready"),
        }
        code, message = mapping.get(exc.status_code, ("http_error", "Request could not be served"))
        response = error_response(request, exc.status_code, code, message)
        if exc.status_code == 401:
            response.headers["WWW-Authenticate"] = "Bearer"
        return response

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        return error_response(request, 500, "internal_error", "An unexpected error occurred")
