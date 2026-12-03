"""The browser facade reuses M6 contracts and authenticates only through M2."""

from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from services.gateway.app import create_app


def profile(request: httpx.Request) -> httpx.Response:
    assert request.headers["Authorization"] == "Bearer sample"
    return httpx.Response(
        200,
        json={
            "user_id": str(uuid4()),
            "skills": [],
            "interests": [],
            "hours_per_week": 10,
            "weeks_available": 12,
            "team_size": 1,
            "compute": "laptop",
            "goal": "course_project",
            "profile_version": 1,
            "updated_at": datetime.now(UTC).isoformat(),
        },
    )


def test_search_auth_filters_and_credential_isolation() -> None:
    calls: list[httpx.Request] = []

    def search(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        assert request.url.path == "/search"
        assert "Authorization" not in request.headers and "X-User-ID" not in request.headers
        assert request.headers["X-Request-ID"]
        return httpx.Response(200, json={"items": [], "method": "hybrid"})

    with TestClient(
        create_app(
            transport=httpx.MockTransport(profile), knowledge_transport=httpx.MockTransport(search)
        )
    ) as client:
        assert client.post("/evidence/search", json={"query": "Python"}).status_code == 401
        assert not calls
        headers = {"Authorization": "Bearer sample"}
        response = client.post(
            "/evidence/search",
            headers=headers,
            json={
                "query": "Python",
                "source": "github",
                "niche": "education",
                "since": "2026-01-01",
                "limit": 5,
            },
        )
        assert response.status_code == 200 and response.json() == {"items": [], "method": "hybrid"}
        import json

        assert json.loads(calls[0].content)["since"] == "2026-01-01"
        for invalid in (
            {"query": " "},
            {"query": "x", "limit": 21},
            {"query": "x", "service_url": "https://evil.example"},
        ):
            assert client.post("/evidence/search", headers=headers, json=invalid).status_code == 422
        assert len(calls) == 1


@pytest.mark.parametrize(
    "status,body",
    [
        (302, {}),
        (500, {"private": "secret"}),
        (200, {"private": "secret"}),
        (200, {"items": [{"url": "javascript:alert(1)"}]}),
    ],
)
def test_upstream_failures_never_leak_or_become_success(
    status: int, body: dict[str, object]
) -> None:
    with TestClient(
        create_app(
            transport=httpx.MockTransport(profile),
            knowledge_transport=httpx.MockTransport(
                lambda request: httpx.Response(status, json=body)
            ),
        )
    ) as client:
        response = client.post(
            "/evidence/search", json={"query": "Python"}, headers={"Authorization": "Bearer sample"}
        )
        assert response.status_code == 503 and "secret" not in response.text


def test_expired_session_never_reaches_knowledge_base() -> None:
    def unexpected(request: httpx.Request) -> httpx.Response:
        raise AssertionError("M6 called for expired session")

    failure = {
        "error": {"code": "authentication_required", "message": "Expired"},
        "request_id": str(uuid4()),
    }
    with TestClient(
        create_app(
            transport=httpx.MockTransport(lambda request: httpx.Response(401, json=failure)),
            knowledge_transport=httpx.MockTransport(unexpected),
        )
    ) as client:
        assert (
            client.post(
                "/evidence/search", json={"query": "x"}, headers={"Authorization": "Bearer sample"}
            ).status_code
            == 401
        )
