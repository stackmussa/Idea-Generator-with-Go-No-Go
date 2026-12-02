"""Real M1 -> M2 -> PostgreSQL/Redis smoke and restart test, explicitly enabled."""

import os
import secrets
import subprocess
import time
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import create_engine, delete, select

from services.profile.models import Idea, IdeaVersion, Profile, User


def wait_ready(client: httpx.Client) -> None:
    deadline = time.monotonic() + 40
    while time.monotonic() < deadline:
        try:
            if client.get("/ready").status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.25)
    pytest.fail("Step 2 stack did not become ready within 40 seconds")


@pytest.mark.skipif(not os.getenv("GATEWAY_TEST_URL"), reason="GATEWAY_TEST_URL not configured")
def test_real_gateway_profile_storage_and_dependency_recovery() -> None:
    email = f"step2-{uuid4().hex}@example.com"
    credentials = {"email": email, "password": (secrets.token_urlsafe(24) + "!")}
    user_id: UUID | None = None
    with httpx.Client(base_url=os.environ["GATEWAY_TEST_URL"], timeout=5) as client:
        try:
            wait_ready(client)
            registration = client.post("/auth/register", json=credentials)
            assert registration.status_code == 201
            user_id = UUID(registration.json()["id"])
            login = client.post("/auth/login", json=credentials)
            assert login.status_code == 200
            client.headers["Authorization"] = "Bearer " + login.json()["access_token"]
            payload = {"skills": ["Python", "React", "SQL", "Git", "Problem solving"], "hours_per_week": 10, "weeks_available": 12,
                       "team_size": 2, "compute": "laptop", "goal": "course_project"}
            first = client.put("/profile", json=payload)
            assert first.status_code == 200 and first.json()["profile_version"] == 1
            changed = client.put("/profile", json=payload | {"hours_per_week": 20})
            assert changed.status_code == 200 and changed.json()["profile_version"] == 2
            assert client.get("/profile").headers["X-Cache"] == "HIT"
            idea = client.post("/ideas", json={"title": "Study helper", "text": "Draft one"})
            assert idea.status_code == 201
            versions = f"/ideas/{idea.json()['id']}/versions"
            assert client.post(versions, json={"text": "Draft two"}).status_code == 201
            assert [v["version"] for v in client.get(versions).json()] == [1, 2]
            subprocess.run(["docker", "compose", "stop", "redis"], check=True, capture_output=True)
            assert client.get("/profile").status_code == 503
            subprocess.run(["docker", "compose", "start", "redis"], check=True, capture_output=True)
            wait_ready(client)
            subprocess.run(["docker", "compose", "restart", "profile"], check=True, capture_output=True)
            wait_ready(client)
            persisted = client.get("/profile")
            assert persisted.status_code == 200 and persisted.json()["profile_version"] == 2
            assert persisted.json()["hours_per_week"] == 20
            assert client.post("/auth/logout").status_code == 204
            assert client.get("/profile").status_code == 401
        finally:
            # Restore only the test stack's cache if a recovery assertion failed.
            subprocess.run(["docker", "compose", "start", "redis"], check=True, capture_output=True)
            if user_id is not None:
                # Remove only this generated account and its records, never reset tables.
                engine = create_engine(os.environ["TEST_DATABASE_URL"])
                with engine.begin() as db:
                    ids = select(Idea.id).where(Idea.user_id == user_id)
                    db.execute(delete(IdeaVersion).where(IdeaVersion.idea_id.in_(ids)))
                    db.execute(delete(Idea).where(Idea.user_id == user_id))
                    db.execute(delete(Profile).where(Profile.user_id == user_id))
                    db.execute(delete(User).where(User.id == user_id))
                engine.dispose()
