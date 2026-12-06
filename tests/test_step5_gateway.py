"""Real in-process M1/M2/M3/M11 APIs + isolated SQL DB; controlled model/retrieval.

This verifies application plumbing, not Qwen or the live evidence corpus.
"""

import asyncio
from uuid import UUID

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from services.gateway.app import create_app as gateway_app
from services.orchestrator.product import ProductDependencies
from services.orchestrator.product_app import create_product_app
from services.profile.app import create_app as profile_app
from services.profile.config import Settings
from shared.decision import EvaluatedIdea, PersistEvaluation, ProductRun
from tests.helpers import MemoryStore
from tests.test_profile_api import account, profile_payload
from tests.test_step5_workflow import MemoryDependencies


class ApiStorageDependencies(MemoryDependencies):
    async def save(self, run: ProductRun) -> None:
        await ProductDependencies.save(self, run)

    async def load(self, run_id: UUID, user_id: UUID) -> ProductRun | None:
        return await ProductDependencies.load(self, run_id, user_id)

    async def persist(self, request: PersistEvaluation) -> EvaluatedIdea:
        return await ProductDependencies.persist(self, request)


def test_gateway_validate_whatif_compare_history_and_cross_user_isolation(
    engine: Engine, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("WORKFLOW_MODE", "step5")
    monkeypatch.setenv("WORKFLOW_SERVICE_TOKEN", "t" * 40)
    m2 = profile_app(Settings(database_url="unused"), engine, MemoryStore())
    with TestClient(m2) as setup:
        _, token = account(setup)
        _, other = account(setup, "other-pipeline@example.com")
        headers = {"Authorization": f"Bearer {token}"}
        stranger = {"Authorization": f"Bearer {other}"}
        for auth in (headers, stranger):
            assert setup.put("/profile", json=profile_payload(), headers=auth).status_code == 200

        async def run() -> None:
            async with httpx.AsyncClient(
                base_url="http://profile",
                transport=httpx.ASGITransport(app=m2),
                headers={"X-Workflow-Token": "t" * 40},
            ) as storage:
                deps = ApiStorageDependencies()
                deps.clients["profile"] = storage
                m3 = create_product_app(deps)
                async with m3.router.lifespan_context(m3):
                    m1 = gateway_app(
                        transport=httpx.ASGITransport(app=m2),
                        orchestrator_transport=httpx.ASGITransport(app=m3),
                        rate_limit=1000,
                    )
                    async with m1.router.lifespan_context(m1):
                        async with httpx.AsyncClient(
                            base_url="http://gateway", transport=httpx.ASGITransport(app=m1)
                        ) as client:
                            assert (
                                await client.post(
                                    "/validate", json={"idea": {"title": "Test", "text": "Scope"}}
                                )
                            ).status_code == 401
                            request = {
                                "idea": {
                                    "title": "Offline planner",
                                    "text": "An offline planner for university students to export portable study schedules",
                                    "source": "own",
                                }
                            }
                            accepted = await client.post("/validate", json=request, headers=headers)
                            assert accepted.status_code == 202, accepted.text
                            run_id = accepted.json()["run_id"]
                            task = m3.state.runtime.tasks.get(UUID(run_id))
                            if task:
                                await task
                            result = await client.get(f"/runs/{run_id}", headers=headers)
                            assert (
                                result.status_code == 200 and result.json()["status"] == "completed"
                            ), result.text
                            evaluation = result.json()["results"][0]
                            idea_id = evaluation["idea_id"]
                            assert (
                                await client.get(f"/runs/{run_id}", headers=stranger)
                            ).status_code == 404
                            assert (
                                await client.get(f"/runs/{run_id}/events?after=2", headers=headers)
                            ).json()["events"][0]["sequence"] == 3
                            changed = await client.post(
                                f"/ideas/{idea_id}/whatif",
                                headers=headers,
                                json={
                                    "baseline_version": 1,
                                    "text": "Only offline schedule export for a single university class, using local storage",
                                },
                            )
                            assert changed.status_code == 202, changed.text
                            task = m3.state.runtime.tasks.get(UUID(changed.json()["run_id"]))
                            if task:
                                await task
                            history = await client.get(
                                f"/ideas/{idea_id}/evaluations", headers=headers
                            )
                            assert [value["version"] for value in history.json()] == [1, 2]
                            assert history.json()[0] == evaluation
                            assert (
                                await client.get(
                                    f"/compare?first={idea_id}&second={idea_id}", headers=headers
                                )
                            ).json()["compatible_configuration"]
                            assert (
                                await client.get(
                                    f"/compare?first={idea_id}&second={idea_id}", headers=stranger
                                )
                            ).status_code == 404
                            assert (await client.get("/evaluations", headers=stranger)).json() == []
                            measured = await client.get("/metrics/evaluation", headers=headers)
                            assert measured.status_code == 200
                            assert measured.json()["evaluations"] == 2
                            assert measured.json()["drift_status"] == "insufficient_data"
                            assert measured.json()["scoring_performance"] is None
                            assert (await client.get("/metrics/evaluation", headers=stranger)).json()[
                                "evaluations"] == 0
                            forbidden = request | {"idea_id": idea_id}
                            assert (
                                await client.post("/validate", json=forbidden, headers=stranger)
                            ).status_code == 404
                            assert (
                                await client.post(
                                    f"/ideas/{idea_id}/whatif",
                                    headers=headers,
                                    json={
                                        "baseline_version": 1,
                                        "text": "A stale change must not override newer versions",
                                    },
                                )
                            ).status_code == 409

        asyncio.run(run())
