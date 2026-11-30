from datetime import UTC, datetime
from uuid import uuid4

import httpx
from fastapi.testclient import TestClient

from services.gateway.app import create_app


def test_gateway_injects_only_authenticated_profile_and_owner() -> None:
    user_id, run_id = str(uuid4()), str(uuid4())
    now = datetime.now(UTC).isoformat()

    def profile(request: httpx.Request) -> httpx.Response:
        assert request.headers["Authorization"] == "Bearer test-token"
        return httpx.Response(
            200,
            json={
                "user_id": user_id,
                "skills": [],
                "interests": ["study"],
                "hours_per_week": 10,
                "weeks_available": 12,
                "team_size": 2,
                "compute": "laptop",
                "goal": "course_project",
                "profile_version": 1,
                "updated_at": now,
            },
        )

    def runtime(request: httpx.Request) -> httpx.Response:
        import json

        if request.method == "POST":
            data = json.loads(request.content)
            assert data["profile"]["user_id"] == user_id
            assert "Authorization" not in request.headers
            return httpx.Response(202, json={"run_id": run_id, "status": "queued"})
        assert request.headers["X-User-ID"] == user_id
        return httpx.Response(
            200,
            json={
                "run_id": run_id,
                "user_id": user_id,
                "kind": "discover",
                "status": "queued",
                "created_at": now,
                "updated_at": now,
            },
        )

    with TestClient(
        create_app(
            transport=httpx.MockTransport(profile),
            orchestrator_transport=httpx.MockTransport(runtime),
        )
    ) as client:
        headers = {"Authorization": "Bearer test-token", "X-User-ID": "forged"}
        assert client.post("/discover", json={}, headers=headers).status_code == 202
        assert (
            client.post(
                "/validate", json={"idea": {"title": "Study", "text": "Plan"}}, headers=headers
            ).status_code
            == 202
        )
        assert client.get(f"/runs/{run_id}", headers=headers).status_code == 200
        assert client.post("/discover", json={}).status_code == 401
        assert (
            client.post("/discover", json={"user_id": user_id}, headers=headers).status_code == 422
        )


def test_runtime_failure_is_not_a_successful_workflow() -> None:
    def profile(request: httpx.Request) -> httpx.Response:
        return httpx.Response(503)

    with TestClient(create_app(transport=httpx.MockTransport(profile))) as client:
        assert (
            client.post("/discover", json={}, headers={"Authorization": "Bearer t"}).status_code
            == 503
        )
