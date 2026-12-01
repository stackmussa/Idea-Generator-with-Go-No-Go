from datetime import date, datetime, UTC
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from services.gateway.app import create_app
from services.niche_analyst.analysis import analyze
from shared.niches import NicheRequest


def test_gateway_auth_validation_and_internal_boundary() -> None:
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
                "team_size": 2,
                "compute": "laptop",
                "goal": "course_project",
                "profile_version": 1,
                "updated_at": datetime.now(UTC).isoformat(),
            },
        )

    def niche(request: httpx.Request) -> httpx.Response:
        assert "Authorization" not in request.headers
        assert request.url.path == "/analyze" and "X-Request-ID" in request.headers
        body = analyze([], NicheRequest(as_of=date(2026, 12, 1)), "a" * 64)
        return httpx.Response(200, json=body.model_dump(mode="json"))

    with TestClient(
        create_app(
            transport=httpx.MockTransport(profile), niche_transport=httpx.MockTransport(niche)
        )
    ) as client:
        assert client.post("/niches/analyze", json={}).status_code == 401
        response = client.post(
            "/niches/analyze", json={}, headers={"Authorization": "Bearer sample"}
        )
        assert response.status_code == 200 and response.json()["total_cards"] == 0
        assert client.post("/niches/analyze", json={"months": -1}).status_code == 422
        assert (
            client.post("/niches/analyze", json={"service_url": "https://evil.test"}).status_code
            == 422
        )


def test_malformed_analyst_output_is_never_forwarded_as_success() -> None:
    def profile(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "user_id": str(uuid4()),
                "skills": [],
                "interests": [],
                "hours_per_week": 10,
                "weeks_available": 12,
                "team_size": 2,
                "compute": "laptop",
                "goal": "course_project",
                "profile_version": 1,
                "updated_at": datetime.now(UTC).isoformat(),
            },
        )

    with TestClient(
        create_app(
            transport=httpx.MockTransport(profile),
            niche_transport=httpx.MockTransport(
                lambda request: httpx.Response(200, json={"private": "must not leak"})
            ),
        )
    ) as client:
        assert (
            client.post(
                "/niches/analyze", json={}, headers={"Authorization": "Bearer sample"}
            ).status_code
            == 503
        )
        assert (
            "must not leak"
            not in client.post(
                "/niches/analyze", json={}, headers={"Authorization": "Bearer sample"}
            ).text
        )
