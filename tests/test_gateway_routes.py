import json
from datetime import UTC, datetime
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from services.gateway.app import create_app


def test_gateway_passes_credentials_without_masking_or_accepting_user_headers() -> None:
    def upstream(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/auth/login"
        assert json.loads(request.content)["password"] == "  a long password!  "
        assert "X-User-ID" not in request.headers
        return httpx.Response(
            200, json={"access_token": "a" * 43, "token_type": "bearer", "expires_in": 3600}
        )

    with TestClient(create_app(transport=httpx.MockTransport(upstream))) as client:
        response = client.post(
            "/auth/login",
            json={"email": "U@example.com", "password": "  a long password!  "},
            headers={"X-User-ID": "fake"},
        )
        assert response.status_code == 200 and response.json()["access_token"] == "a" * 43


def test_gateway_validates_request_before_calling_m2() -> None:
    def unexpected(request: httpx.Request) -> httpx.Response:
        raise AssertionError("Invalid request must not reach M2")

    with TestClient(create_app(transport=httpx.MockTransport(unexpected))) as client:
        assert (
            client.post("/auth/register", json={"email": "bad", "password": "short"}).status_code
            == 422
        )
        assert client.put("/profile", json={"user_id": str(uuid4())}).status_code == 422
        assert client.get("/ideas?limit=101").status_code == 422
        assert client.get("/ideas/not-a-uuid/versions").status_code == 422


def test_gateway_rejects_oversize_and_streamed_bodies() -> None:
    with TestClient(create_app()) as client:
        assert client.post("/auth/register", content=b"x" * 70000).status_code == 413
        response = client.post("/auth/register", content=iter([b"x" * 40000, b"x" * 40000]))
        assert response.status_code == 413


def test_gateway_rejects_bad_upstream_contract_and_redirects() -> None:
    for status, data in [(200, {"password_hash": "private hash"}), (302, {})]:

        def upstream(request: httpx.Request) -> httpx.Response:
            return httpx.Response(
                status, json=data, headers={"Location": "https://external.invalid"}
            )

        with TestClient(create_app(transport=httpx.MockTransport(upstream))) as client:
            response = client.post(
                "/auth/login", json={"email": "u@example.com", "password": "a long password!"}
            )
            assert response.status_code == 502 and "private" not in response.text


def test_gateway_sanitizes_upstream_errors_and_keeps_request_id() -> None:
    def upstream(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer example-token"
        return httpx.Response(
            401,
            json={
                "error": {"code": "authentication_required", "message": "private connection info"},
                "request_id": str(uuid4()),
            },
        )

    with TestClient(create_app(transport=httpx.MockTransport(upstream))) as client:
        response = client.get("/profile", headers={"Authorization": "Bearer example-token"})
        assert response.status_code == 401 and "private" not in response.text
        assert response.json()["request_id"] == response.headers["X-Request-ID"]
        assert response.headers["WWW-Authenticate"] == "Bearer"


def test_gateway_rate_limit_exempts_health() -> None:
    def upstream(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json=[])

    with TestClient(create_app(transport=httpx.MockTransport(upstream), rate_limit=1)) as client:
        assert client.get("/ideas").status_code == 200
        assert client.get("/ideas").status_code == 429
        assert client.get("/health").status_code == 200


def test_registration_uses_public_response_contract() -> None:
    def upstream(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            201,
            json={
                "id": str(uuid4()),
                "email": "u@example.com",
                "created_at": datetime.now(UTC).isoformat(),
            },
        )

    with TestClient(create_app(transport=httpx.MockTransport(upstream))) as client:
        response = client.post(
            "/auth/register", json={"email": "u@example.com", "password": "a long password!"}
        )
        assert response.status_code == 201 and "password" not in response.text
