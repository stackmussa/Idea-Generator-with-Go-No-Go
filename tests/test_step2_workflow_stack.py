"""Explicit real-container Step 2 demo: no external collection or real scores."""

import os
import secrets
import time
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import create_engine, delete

from services.profile.models import Profile, User
from shared.workflow import FoundationResult, RunRecord


@pytest.mark.skipif(not os.getenv("STEP2_GATEWAY_URL"), reason="Step 2 stack not configured")
def test_gateway_to_runtime_tools_knowledge_and_mock_model() -> None:
    email = f"step2-runtime-{uuid4().hex}@example.com"
    user_id: UUID | None = None
    with httpx.Client(base_url=os.environ["STEP2_GATEWAY_URL"], timeout=5) as client:
        try:
            credentials = {"email": email, "password": (secrets.token_urlsafe(24) + "!")}
            registered = client.post("/auth/register", json=credentials)
            assert registered.status_code == 201
            user_id = UUID(registered.json()["id"])
            login = client.post("/auth/login", json=credentials)
            assert login.status_code == 200
            client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
            profile = {
                "skills": ["Python", "React", "SQL", "Git", "Problem solving"],
                "hours_per_week": 10,
                "weeks_available": 12,
                "team_size": 2,
                "compute": "laptop",
                "goal": "course_project",
                "interests": ["study"],
            }
            assert client.put("/profile", json=profile).status_code == 200
            for endpoint, payload in [
                ("/discover", {"niche": "study"}),
                ("/validate", {"idea": {"title": "Study helper", "text": "Study planning"}}),
            ]:
                accepted = client.post(endpoint, json=payload)
                assert accepted.status_code == 202, accepted.text
                run_id = accepted.json()["run_id"]
                deadline = time.monotonic() + 20
                while time.monotonic() < deadline:
                    response = client.get(f"/runs/{run_id}")
                    assert response.status_code == 200
                    record = RunRecord.model_validate(response.json())
                    if record.status in {"completed", "failed"}:
                        break
                    time.sleep(0.1)
                else:
                    pytest.fail("Workflow did not finish")
                assert record.status == "completed", record.error
                result = FoundationResult.model_validate(record.result)
                assert result.mock and result.tool_mock and result.evidence
                assert all(item.synthetic for item in result.evidence)
                assert all(score.mock for score in result.scores)
                assert "verdict" not in result.model_dump()
                denied = client.get(f"/runs/{run_id}", headers={"Authorization": "Bearer invalid"})
                assert denied.status_code == 401
            assert client.post("/auth/logout").status_code == 204
        finally:
            if user_id is not None:
                engine = create_engine(os.environ["TEST_DATABASE_URL"])
                with engine.begin() as db:
                    db.execute(delete(Profile).where(Profile.user_id == user_id))
                    db.execute(delete(User).where(User.id == user_id))
                engine.dispose()
