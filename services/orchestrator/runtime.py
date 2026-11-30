"""Bounded, testable state transitions with explicit failed terminal states."""

import asyncio
from datetime import UTC, datetime
from typing import Protocol
from uuid import UUID, uuid4

import httpx
from pydantic import ValidationError
from redis.exceptions import RedisError

from services.orchestrator.store import RunStore
from shared.contracts import IdeaInput
from shared.evidence import SearchRequest, SearchResponse
from shared.scoring import DimensionScore, ScoreRequest
from shared.tool_contracts import FetchRequest, FetchResponse
from shared.workflow import FoundationResult, RunRecord, RunStatus, WorkflowInput


class Dependencies(Protocol):
    async def fetch(self) -> FetchResponse: ...
    async def search(self, query: SearchRequest) -> SearchResponse: ...
    async def score(self, query: ScoreRequest) -> DimensionScore: ...


class HttpDependencies:
    def __init__(
        self, tools: httpx.AsyncClient, kb: httpx.AsyncClient, scorer: httpx.AsyncClient
    ) -> None:
        self.tools, self.kb, self.scorer = tools, kb, scorer

    async def fetch(self) -> FetchResponse:
        body = FetchRequest.model_validate({"url": "https://example.com/step2-demo"})
        response = await self.tools.post("/fetch", json=body.model_dump(mode="json"))
        response.raise_for_status()
        return FetchResponse.model_validate(response.json())

    async def search(self, query: SearchRequest) -> SearchResponse:
        response = await self.kb.post("/search", json=query.model_dump(mode="json"))
        response.raise_for_status()
        return SearchResponse.model_validate(response.json())

    async def score(self, query: ScoreRequest) -> DimensionScore:
        response = await self.scorer.post("/score", json=query.model_dump(mode="json"))
        response.raise_for_status()
        result = DimensionScore.model_validate(response.json())
        ids = {item.evidence_id for item in query.evidence}
        if (
            not set(result.evidence_ids) <= ids
            or result.dimension != query.dimension
            or result.rubric_version != query.rubric_version
            or not result.mock
        ):
            raise ValueError("Scorer violated the Step 2 contract")
        return result


class Runtime:
    NEXT: dict[RunStatus, RunStatus] = {
        "queued": "fetching",
        "fetching": "retrieving",
        "retrieving": "scoring",
        "scoring": "completed",
    }

    def __init__(self, store: RunStore, dependencies: Dependencies, timeout: float = 12) -> None:
        self.store, self.dependencies, self.timeout = store, dependencies, timeout
        self.tasks: dict[UUID, asyncio.Task[None]] = {}

    async def submit(self, body: WorkflowInput) -> RunRecord:
        if len(self.tasks) >= 20:
            raise RuntimeError("Runtime is at capacity")
        now = datetime.now(UTC)
        run = RunRecord(
            run_id=uuid4(),
            user_id=body.profile.user_id,
            kind=body.kind,
            status="queued",
            created_at=now,
            updated_at=now,
        )
        await self.store.save(run)
        task = asyncio.create_task(self.execute(run, body))
        self.tasks[run.run_id] = task
        task.add_done_callback(lambda done: self.tasks.pop(run.run_id, None))
        return run

    async def transition(
        self,
        run: RunRecord,
        status: RunStatus,
        result: FoundationResult | None = None,
        error: str | None = None,
    ) -> RunRecord:
        if status != "failed" and self.NEXT.get(run.status) != status:
            raise ValueError("Invalid workflow transition")
        run = RunRecord.model_validate(
            run.model_dump()
            | {"status": status, "result": result, "error": error, "updated_at": datetime.now(UTC)}
        )
        await self.store.save(run)
        return run

    async def execute(self, run: RunRecord, body: WorkflowInput) -> None:
        try:
            async with asyncio.timeout(self.timeout):
                run = await self.transition(run, "fetching")
                fetched = await self.dependencies.fetch()
                run = await self.transition(run, "retrieving")
                evidence = await self.dependencies.search(
                    SearchRequest(query=body.query, source="synthetic-demo")
                )
                run = await self.transition(run, "scoring")
                idea = body.idea or IdeaInput(title="Synthetic discovery fixture", text=body.query)
                score = await self.dependencies.score(
                    ScoreRequest(
                        dimension="demand_pain",
                        rubric_version="demand_pain@step2",
                        idea=idea,
                        evidence=evidence.items,
                    )
                )
                if not score.mock or not set(score.evidence_ids) <= {
                    e.evidence_id for e in evidence.items
                }:
                    raise ValueError("Invalid scoring result")
                await self.transition(
                    run,
                    "completed",
                    FoundationResult(
                        kind=body.kind,
                        evidence=evidence.items,
                        scores=[score],
                        tool_mock=fetched.mock,
                    ),
                )
        except (TimeoutError, httpx.TimeoutException):
            await self.fail(run, "dependency_timeout")
        except asyncio.CancelledError:
            await self.fail(run, "runtime_stopped")
        except (httpx.HTTPError, ValueError, ValidationError, RedisError):
            await self.fail(run, "dependency_failure")

    async def fail(self, run: RunRecord, reason: str) -> None:
        try:
            await self.transition(run, "failed", error=reason)
        except RedisError:
            # GET marks an abandoned in-progress run failed after its time bound.
            pass

    async def get(self, run_id: UUID) -> RunRecord | None:
        run = await self.store.load(run_id)
        if run and run.status not in {"completed", "failed"}:
            if (datetime.now(UTC) - run.created_at).total_seconds() > self.timeout + 5:
                return await self.transition(run, "failed", error="runtime_interrupted")
        return run

    async def close(self) -> None:
        tasks = list(self.tasks.values())
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
