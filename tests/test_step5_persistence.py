from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from services.profile.app import create_app
from services.profile.config import Settings
from services.verdict_engine.engine import decide
from shared.decision import PersistEvaluation, ProductRun, Step5Request
from tests.helpers import MemoryStore
from tests.test_profile_api import account
from tests.test_verdict_engine import decision_input


def test_workflow_secret_ownership_history_and_versioned_whatif(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("WORKFLOW_SERVICE_TOKEN", "s" * 40)
    internal = {"X-Workflow-Token": "s" * 40}
    app = create_app(Settings(database_url="unused"), engine, MemoryStore())
    with TestClient(app) as client:
        user, token = account(client)
        _, other_token = account(client, "other-evaluation@example.com")
        headers = {"Authorization": f"Bearer {token}"}
        other = {"Authorization": f"Bearer {other_token}"}
        data = decision_input()
        data.profile.user_id = UUID(user)
        run = ProductRun(
            revision=1,
            run_id=uuid4(),
            user_id=UUID(user),
            kind="validate",
            status="persisting",
            request=Step5Request(kind="validate", profile=data.profile, idea=data.idea),
            created_at=data.profile.updated_at.isoformat(),
            updated_at=data.profile.updated_at.isoformat(),
        )
        path = f"/internal/workflows/{run.run_id}"
        assert client.put(path, json=run.model_dump(mode="json")).status_code == 403
        assert (
            client.put(path, json=run.model_dump(mode="json"), headers=internal).status_code == 200
        )
        assert client.put(path, json=run.model_dump(mode="json"), headers=internal).status_code == 409
        assert (
            client.get(path, params={"user_id": str(uuid4())}, headers=internal).status_code == 404
        )
        persist = PersistEvaluation(
            user_id=UUID(user),
            run_id=run.run_id,
            idea=data.idea,
            snapshot=data,
            decision=decide(data),
        )
        first = client.post(
            "/internal/evaluations", json=persist.model_dump(mode="json"), headers=internal
        )
        assert first.status_code == 200, first.text
        assert (
            client.post(
                "/internal/evaluations", json=persist.model_dump(mode="json"), headers=internal
            ).json()
            == first.json()
        )
        idea_id = first.json()["idea_id"]
        assert len(client.get(f"/ideas/{idea_id}/evaluations", headers=headers).json()) == 1
        assert client.get(f"/ideas/{idea_id}/evaluations", headers=other).status_code == 404
        assert client.get("/evaluations", headers=other).json() == []
        revised = data.model_copy(deep=True)
        revised.idea.text = "Narrowed scope: offline export only, for one university class"
        next_run = run.model_copy(deep=True)
        next_run.run_id = uuid4()
        next_run.kind = "whatif"
        next_run.request = Step5Request(
            kind="whatif",
            profile=data.profile,
            idea=revised.idea,
            idea_id=UUID(idea_id),
            baseline_version=1,
        )
        assert (
            client.put(
                f"/internal/workflows/{next_run.run_id}",
                json=next_run.model_dump(mode="json"),
                headers=internal,
            ).status_code
            == 200
        )
        changed = PersistEvaluation(
            user_id=UUID(user),
            run_id=next_run.run_id,
            idea=revised.idea,
            idea_id=UUID(idea_id),
            baseline_version=1,
            append_version=True,
            snapshot=revised,
            decision=decide(revised),
        )
        second = client.post(
            "/internal/evaluations", json=changed.model_dump(mode="json"), headers=internal
        )
        assert second.status_code == 200 and second.json()["version"] == 2, second.text
        assert (
            client.post(
                "/internal/evaluations", json=changed.model_dump(mode="json"), headers=internal
            ).json()
            == second.json()
        )
        versions = client.get(f"/ideas/{idea_id}/versions", headers=headers).json()
        assert [version["version"] for version in versions] == [1, 2]
        assert versions[0]["text"] == data.idea.text
        assert len(client.get("/evaluations", headers=headers).json()) == 2
        assert (
            client.get(f"/ideas/{idea_id}/evaluations", headers=headers).json()[0] == first.json()
        )
        stale = changed.model_copy(deep=True)
        stale.idea.text += " plus another change"
        stale.snapshot.idea.text = stale.idea.text
        assert (
            client.post(
                "/internal/evaluations", json=stale.model_dump(mode="json"), headers=internal
            ).status_code
            == 409
        )
