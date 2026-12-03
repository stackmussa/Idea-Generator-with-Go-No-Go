"""Exercise shared validation/error contracts through a real FastAPI application.

Routes here are test fixtures, not a pretend production authentication service.
"""

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from shared.api import configure_api
from shared.contracts import (
    ErrorResponse,
    LoginRequest,
    RegistrationRequest,
    SessionResponse,
    StudentProfileInput,
    StudentProfileResponse,
    UserResponse,
)


def contract_app() -> FastAPI:
    app = FastAPI()
    configure_api(app)

    @app.post("/auth/register", response_model=UserResponse, status_code=201)
    def credentials(body: RegistrationRequest) -> UserResponse:
        return UserResponse(id=uuid4(), email=body.email, created_at=datetime.now(UTC))

    @app.put("/profile", response_model=StudentProfileResponse)
    def profile(body: StudentProfileInput) -> StudentProfileResponse:
        return StudentProfileResponse(
            **body.model_dump(), user_id=uuid4(), profile_version=1, updated_at=datetime.now(UTC)
        )

    @app.get("/denied")
    def denied() -> None:
        raise HTTPException(401, "do not expose this private detail")

    @app.get("/crash")
    def crash() -> None:
        raise RuntimeError("private database password")

    @app.post("/auth/login", response_model=SessionResponse)
    def issue_token(body: LoginRequest) -> SessionResponse:
        return SessionResponse(access_token="s" * 43, expires_in=3600)

    return app


def test_validation_does_not_echo_credentials() -> None:
    with TestClient(contract_app()) as client:
        response = client.post("/auth/register", json={"email": "bad", "password": "sensitive"})
        assert response.status_code == 422
        body = ErrorResponse.model_validate(response.json())
        assert body.error.code == "validation_error"
        assert "sensitive" not in response.text
        assert response.headers["X-Request-ID"] == str(body.request_id)


@pytest.mark.parametrize(
    "path,status,code",
    [
        ("/missing", 404, "not_found"),
        ("/denied", 401, "authentication_required"),
        ("/crash", 500, "internal_error"),
    ],
)
def test_errors_have_same_safe_envelope(path: str, status: int, code: str) -> None:
    with TestClient(contract_app(), raise_server_exceptions=False) as client:
        response = client.get(path)
        assert response.status_code == status
        assert ErrorResponse.model_validate(response.json()).error.code == code
        assert "private" not in response.text
        assert response.headers["Cache-Control"] == "no-store"
        if status == 401:
            assert response.headers["WWW-Authenticate"] == "Bearer"


def test_request_id_is_reused_only_if_valid_uuid() -> None:
    with TestClient(contract_app()) as client:
        request_id = str(uuid4())
        assert (
            client.get("/missing", headers={"X-Request-ID": request_id}).headers["X-Request-ID"]
            == request_id
        )
        generated = client.get("/missing", headers={"X-Request-ID": "untrusted"}).headers[
            "X-Request-ID"
        ]
        assert str(UUID(generated)) == generated


def test_login_contract_returns_token_without_masking_it() -> None:
    with TestClient(contract_app()) as client:
        response = client.post(
            "/auth/login", json={"email": "u@example.com", "password": "a long password!"}
        )
        assert response.json() == {
            "access_token": "s" * 43,
            "token_type": "bearer",
            "expires_in": 3600,
        }
        assert response.headers["Cache-Control"] == "no-store"


def test_openapi_uses_canonical_registration_schema() -> None:
    schema = contract_app().openapi()["components"]["schemas"]["RegistrationRequest"]
    assert schema["additionalProperties"] is False
    assert schema["properties"]["password"]["writeOnly"] is True


def test_openapi_documents_the_errors_actually_returned() -> None:
    responses = contract_app().openapi()["paths"]["/auth/register"]["post"]["responses"]
    for status in (401, 422, 500, 503):
        ref = responses[str(status)]["content"]["application/json"]["schema"]["$ref"]
        assert ref == "#/components/schemas/ErrorResponse"


def test_registration_returns_public_fields_only() -> None:
    with TestClient(contract_app()) as client:
        response = client.post(
            "/auth/register", json={"email": "U@example.com", "password": "a long password!"}
        )
        assert response.status_code == 201
        assert UserResponse.model_validate(response.json()).email == "u@example.com"
        assert set(response.json()) == {"id", "email", "created_at"}


def test_profile_request_and_response_share_one_schema() -> None:
    payload = {
        "skills": ["Python", "React", "SQL", "Git", "Problem solving"],
        "hours_per_week": 10,
        "weeks_available": 12,
        "team_size": 2,
        "compute": "laptop",
        "goal": "course_project",
    }
    with TestClient(contract_app()) as client:
        response = client.put("/profile", json=payload)
        assert response.status_code == 200
        assert StudentProfileResponse.model_validate(response.json()).profile_version == 1
        payload["user_id"] = str(uuid4())
        assert client.put("/profile", json=payload).status_code == 422
