import asyncio
import time
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from services.orchestrator.app import create_app
from services.orchestrator.runtime import Runtime
from services.scorer.service import mock_score
from shared.contracts import StudentProfileResponse
from shared.evidence import EvidenceItem, SearchRequest, SearchResponse
from shared.scoring import DimensionScore, ScoreRequest
from shared.tool_contracts import FetchResponse
from shared.workflow import RunRecord, FoundationResult


class Runs:
    def __init__(self) -> None:
        self.data: dict[UUID, RunRecord] = {}
        self.states: list[str] = []

    async def save(self, run: RunRecord) -> None:
        self.data[run.run_id] = run
        self.states.append(run.status)

    async def load(self, run_id: UUID) -> RunRecord | None:
        return self.data.get(run_id)

    async def ping(self) -> None:
        pass

    async def close(self) -> None:
        pass


class MockServices:
    def __init__(self, failure: str | None = None) -> None:
        self.failure = failure

    async def fetch(self) -> FetchResponse:
        if self.failure == "timeout":
            await asyncio.sleep(1)
        if self.failure == "invalid":
            raise ValueError("private malformed service detail")
        return FetchResponse.model_validate(
            {
                "url": "https://example.com/demo",
                "text": "demo",
                "fetched_at": datetime.now(UTC),
                "mock": True,
            }
        )

    async def search(self, query: SearchRequest) -> SearchResponse:
        return SearchResponse(
            items=[
                EvidenceItem.model_validate(
                    {
                        "evidence_id": "demo#c0",
                        "card_id": "demo",
                        "quote": "Synthetic study",
                        "source": "synthetic",
                        "url": "https://example.com",
                        "retrieved_at": datetime.now(UTC),
                        "synthetic": True,
                    }
                )
            ]
        )

    async def score(self, query: ScoreRequest) -> DimensionScore:
        return mock_score(query)


def profile() -> StudentProfileResponse:
    return StudentProfileResponse(
        user_id=uuid4(),
        skills=["Python"],
        hours_per_week=10,
        weeks_available=12,
        team_size=2,
        goal="course_project",
        compute="laptop",
        profile_version=1,
        updated_at=datetime.now(UTC),
    )


def poll(client: TestClient, run_id: str, owner: str) -> dict[str, object]:
    for _ in range(100):
        response = client.get(f"/runs/{run_id}", headers={"X-User-ID": owner})
        assert response.status_code == 200
        data = response.json()
        if data["status"] in {"completed", "failed"}:
            return data  # type: ignore[no-any-return]
        time.sleep(0.01)
    pytest.fail("Run did not finish")


@pytest.mark.parametrize("kind", ["discover", "validate"])
def test_both_workflows_are_bounded_state_machines(kind: str) -> None:
    store, student = Runs(), profile()
    with TestClient(create_app(store, MockServices())) as client:
        payload = {"kind": kind, "query": "study", "profile": student.model_dump(mode="json")}
        if kind == "validate":
            payload["idea"] = {"title": "Study helper", "text": "Study plan"}
        started = client.post("/runs", json=payload)
        assert started.status_code == 202
        run_id = started.json()["run_id"]
        result = poll(client, run_id, str(student.user_id))
        assert result["status"] == "completed"
        fixture = FoundationResult.model_validate(result["result"])
        assert fixture.mock and "verdict" not in fixture.model_dump()
        assert store.states == ["queued", "fetching", "retrieving", "scoring", "completed"]
        assert client.get(f"/runs/{run_id}", headers={"X-User-ID": str(uuid4())}).status_code == 404


@pytest.mark.parametrize(
    "failure,reason", [("timeout", "dependency_timeout"), ("invalid", "dependency_failure")]
)
def test_timeouts_and_invalid_dependencies_record_safe_failures(failure: str, reason: str) -> None:
    student = profile()
    with TestClient(create_app(Runs(), MockServices(failure), timeout=0.03)) as client:
        accepted = client.post(
            "/runs",
            json={"kind": "discover", "query": "study", "profile": student.model_dump(mode="json")},
        )
        record = poll(client, accepted.json()["run_id"], str(student.user_id))
        assert record["status"] == "failed" and record["error"] == reason
        assert "private" not in str(record)


def test_missing_idea_validation_and_abandoned_run() -> None:
    student, store = profile(), Runs()
    with TestClient(create_app(store, MockServices(), timeout=0.1)) as client:
        assert (
            client.post(
                "/runs",
                json={
                    "kind": "validate",
                    "query": "study",
                    "profile": student.model_dump(mode="json"),
                },
            ).status_code
            == 422
        )
        old = datetime.now(UTC) - timedelta(seconds=60)
        record = RunRecord(
            run_id=uuid4(),
            user_id=student.user_id,
            kind="discover",
            status="queued",
            created_at=old,
            updated_at=old,
        )
        store.data[record.run_id] = record
        assert (
            client.get(
                f"/runs/{record.run_id}", headers={"X-User-ID": str(student.user_id)}
            ).json()["error"]
            == "runtime_interrupted"
        )


def test_invalid_transition_does_not_mutate_run() -> None:
    async def check() -> None:
        store = Runs()
        runtime = Runtime(store, MockServices())
        now = datetime.now(UTC)
        record = RunRecord(
            run_id=uuid4(),
            user_id=uuid4(),
            kind="discover",
            status="queued",
            created_at=now,
            updated_at=now,
        )
        with pytest.raises(ValueError):
            await runtime.transition(record, "completed")

    asyncio.run(check())
