"""Opt-in real Docker failure-path acceptance; no mock scores or model claims."""

import os
import secrets
import time
import subprocess
from uuid import UUID, uuid4

import httpx
import pytest
from sqlalchemy import create_engine, delete, select, func

from services.profile.models import Idea, User, WorkflowRun
from shared.decision import ProductRun
from tests.test_profile_api import profile_payload

pytestmark = pytest.mark.skipif(
    not os.getenv("STEP5_GATEWAY_URL") or not os.getenv("TEST_DATABASE_URL"),
    reason="Explicit real Step 5 gateway and test database URLs required",
)


def test_offline_model_failure_is_durable_owned_and_has_no_fabricated_scores() -> None:
    users: list[UUID] = []
    tokens: list[str] = []
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    with httpx.Client(base_url=os.environ["STEP5_GATEWAY_URL"], timeout=10) as client:
        try:
            for _ in range(2):
                credentials = {
                    "email": f"step5-api-{uuid4().hex}@example.com",
                    "password": secrets.token_urlsafe(24) + "!",
                }
                response = client.post("/auth/register", json=credentials)
                assert response.status_code == 201
                users.append(UUID(response.json()["id"]))
                login = client.post("/auth/login", json=credentials)
                assert login.status_code == 200
                token = login.json()["access_token"]
                tokens.append(token)
                assert (
                    client.put(
                        "/profile",
                        json=profile_payload(),
                        headers={"Authorization": f"Bearer {token}"},
                    ).status_code
                    == 200
                )
            owner = {"Authorization": f"Bearer {tokens[0]}"}
            other = {"Authorization": f"Bearer {tokens[1]}"}
            ready = client.get("/workflows/ready", headers=owner)
            if ready.status_code == 200:
                pytest.skip(
                    "This case specifically verifies an unavailable model; real inference has a separate acceptance gate"
                )
            assert ready.status_code == 503
            key = str(uuid4())
            body = {
                "idea": {
                    "title": "Campus study planner",
                    "text": "An offline study planner for university students to export portable schedules",
                    "source": "own",
                }
            }
            accepted = client.post("/validate", json=body, headers=owner | {"Idempotency-Key": key})
            assert accepted.status_code == 202
            run_id = accepted.json()["run_id"]
            deadline = time.monotonic() + 40
            while True:
                response = client.get(f"/runs/{run_id}", headers=owner)
                assert response.status_code == 200
                run = ProductRun.model_validate(response.json())
                if run.status in {"failed", "completed", "cancelled"}:
                    break
                assert time.monotonic() < deadline, (
                    "Real workflow did not finish within the acceptance deadline"
                )
                time.sleep(0.2)
            assert run.status == "failed" and run.error == "model_or_dependency_unavailable"
            assert not run.results
            assert any(event.stage == "scoring" for event in run.events), (
                "Retrieval did not reach the real scorer boundary"
            )
            assert client.get(f"/runs/{run_id}", headers=other).status_code == 404
            events = client.get(f"/runs/{run_id}/events", headers=owner).json()
            assert events["terminal"]
            assert [event["sequence"] for event in events["events"]] == list(
                range(1, len(run.events) + 1)
            )
            repeated = client.post("/validate", json=body, headers=owner | {"Idempotency-Key": key})
            assert repeated.status_code == 202 and repeated.json()["run_id"] == run_id
            assert client.get("/evaluations", headers=owner).json() == []
        finally:
            for token in tokens:
                client.post("/auth/logout", headers={"Authorization": f"Bearer {token}"})
            with engine.begin() as db:
                if users:
                    db.execute(delete(Idea).where(Idea.user_id.in_(users)))
                    db.execute(delete(User).where(User.id.in_(users)))
            engine.dispose()


@pytest.mark.skipif(
    os.getenv("STEP5_ALLOW_RUNTIME_RESTART") != "1",
    reason="Runtime restart must be explicitly enabled",
)
def test_awaiting_clarification_survives_real_runtime_restart() -> None:
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    user_id: UUID | None = None
    token: str | None = None
    with httpx.Client(base_url=os.environ["STEP5_GATEWAY_URL"], timeout=10) as client:
        try:
            credentials = {
                "email": f"step5-recovery-{uuid4().hex}@example.com",
                "password": secrets.token_urlsafe(24) + "!",
            }
            registered = client.post("/auth/register", json=credentials)
            assert registered.status_code == 201
            user_id = UUID(registered.json()["id"])
            token = client.post("/auth/login", json=credentials).json()["access_token"]
            client.headers["Authorization"] = f"Bearer {token}"
            assert client.put("/profile", json=profile_payload()).status_code == 200
            accepted = client.post(
                "/validate", json={"idea": {"title": "Recovery test", "text": "Study planner"}}
            )
            assert accepted.status_code == 202
            run_id = UUID(accepted.json()["run_id"])
            before = ProductRun.model_validate(client.get(f"/runs/{run_id}").json())
            assert before.status == "awaiting_clarification" and before.question
            with engine.connect() as db:
                active = db.scalar(
                    select(func.count())
                    .select_from(WorkflowRun)
                    .where(
                        WorkflowRun.id != run_id,
                        WorkflowRun.payload["status"]
                        .as_string()
                        .not_in(["completed", "failed", "cancelled"]),
                    )
                )
                if active:
                    pytest.skip("Another user's workflow is active; no runtime restart performed")
            subprocess.run(
                ["docker", "restart", "idea-validator-orchestrator-1"],
                check=True,
                capture_output=True,
                timeout=30,
            )
            deadline = time.monotonic() + 30
            while True:
                response = client.get(f"/runs/{run_id}")
                if response.status_code == 200:
                    break
                assert time.monotonic() < deadline, "Runtime did not recover"
                time.sleep(0.2)
            after = ProductRun.model_validate(response.json())
            assert after == before
            answered = client.post(
                f"/runs/{run_id}/answer",
                json={
                    "text": "Students need an offline planner with portable schedule exports and local storage"
                },
            )
            assert answered.status_code == 200 and answered.json()["status"] == "retrieving"
            # Stop this test-owned run immediately; this case verifies persisted
            # clarification and recovery, not model readiness or fabricated scoring.
            cancelled = client.post(f"/runs/{run_id}/cancel")
            assert cancelled.status_code == 200
            assert cancelled.json()["status"] in {"cancelled", "failed", "completed"}
        finally:
            if token:
                client.post("/auth/logout")
            if user_id:
                with engine.begin() as db:
                    db.execute(delete(Idea).where(Idea.user_id == user_id))
                    db.execute(delete(User).where(User.id == user_id))
            engine.dispose()
