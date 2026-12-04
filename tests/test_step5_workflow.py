"""M3/M8/M9 fixture tests. No real model output is used by this suite."""

import asyncio
from uuid import UUID, uuid4

import httpx
import pytest

from services.ideation.app import IdeasInput, brainstorm
from services.orchestrator.product import ProductDependencies, ProductRuntime, retrieval_query
from services.validation.app import ValidationInput, assess
from services.verdict_engine.engine import decide
from shared.decision import (
    Candidate,
    Decision,
    DecisionInput,
    EvaluatedIdea,
    EvidenceSnapshot,
    ModelContext,
    PersistEvaluation,
    ProductRun,
    Step5Request,
)
from shared.grounding import independent_cards, select_evidence
from tests.test_verdict_engine import decision_input


class MemoryDependencies(ProductDependencies):
    def __init__(self) -> None:
        super().__init__({})
        self.records: dict[UUID, ProductRun] = {}
        self.input = decision_input()
        self.fail = False
        self.query = ""

    async def save(self, run: ProductRun) -> None:
        self.records[run.run_id] = run.model_copy(deep=True)

    async def load(self, run_id: UUID, user_id: UUID) -> ProductRun | None:
        run = self.records.get(run_id)
        return run.model_copy(deep=True) if run and run.user_id == user_id else None

    async def retrieve(
        self, query: str, profile_interests: list[str]
    ) -> tuple[EvidenceSnapshot, list[str]]:
        self.query = query
        if self.fail:
            raise httpx.ConnectError("Controlled dependency failure")
        return self.input.evidence, []

    async def assess(self, request: ValidationInput) -> DecisionInput:
        value = self.input.model_copy(deep=True)
        value.idea = request.idea
        value.profile = request.profile
        return value

    async def verdict(self, request: DecisionInput) -> Decision:
        return decide(request)

    async def persist(self, request: PersistEvaluation) -> EvaluatedIdea:
        return EvaluatedIdea(
            idea_id=request.idea_id or uuid4(),
            version=2 if request.append_version else 1,
            run_id=request.run_id,
            title=request.idea.title,
            text=request.idea.text,
            decision=request.decision,
            snapshot=request.snapshot,
        )


def test_validation_persisted_events_idempotency_and_owner() -> None:
    async def run() -> None:
        deps = MemoryDependencies()
        runtime = ProductRuntime(deps)
        request = Step5Request(
            kind="validate",
            profile=deps.input.profile,
            idea=deps.input.idea.model_copy(
                update={
                    "text": "An offline planner for university students to export their study schedules"
                }
            ),
        )
        key = uuid4()
        result = await runtime.start(request, key)
        task = runtime.tasks[result.run_id]
        await task
        saved = await runtime.get(result.run_id, request.profile.user_id)
        assert saved and saved.status == "completed" and saved.results[0].decision.score == 70.5
        assert [event.stage for event in saved.events] == [
            "retrieving",
            "scoring",
            "persisting",
            "completed",
        ]
        assert (await runtime.start(request, key)).run_id == result.run_id
        assert await runtime.get(result.run_id, uuid4()) is None
        with pytest.raises(ValueError):
            await runtime.start(request.model_copy(update={"query": "different"}), key)
        await runtime.close()

    asyncio.run(run())


def test_clarification_resume_cancel_and_restart() -> None:
    async def run() -> None:
        deps = MemoryDependencies()
        runtime = ProductRuntime(deps)
        request = Step5Request(kind="validate", profile=deps.input.profile, idea=deps.input.idea)
        result = await runtime.start(request)
        assert result.status == "awaiting_clarification" and not runtime.tasks
        with pytest.raises(ValueError):
            await runtime.answer(
                result.run_id, uuid4(), "Scope detail for another owner must never be accepted"
            )
        await runtime.answer(
            result.run_id,
            result.user_id,
            "Students need offline study schedules exported from a small local planner",
        )
        await runtime.tasks[result.run_id]
        assert deps.records[result.run_id].status == "completed"
        assert "Students offline schedules" in deps.query
        cancelled = await runtime.start(request)
        assert (await runtime.cancel(cancelled.run_id, cancelled.user_id)).status == "cancelled"  # type: ignore[union-attr]
        stranded = ProductRun(
            run_id=uuid4(),
            user_id=request.profile.user_id,
            kind="validate",
            request=request,
            status="queued",
            created_at="fixture",
            updated_at="fixture",
        )
        await deps.save(stranded)
        recovered = await ProductRuntime(deps).get(stranded.run_id, stranded.user_id)
        assert recovered and recovered.status == "failed" and recovered.error == "runtime_restarted"

    asyncio.run(run())


def test_retrieval_query_does_not_repeat_title_in_clarification() -> None:
    idea = decision_input().idea.model_copy(
        update={"title": "On-device iPhone dictation keyboard"}
    )
    assert retrieval_query(
        idea,
        "Build an iPhone dictation keyboard that cleans up dictated text on-device for users",
    ) == "On-device iPhone dictation keyboard cleans dictated text"


def test_technical_failure_never_completes_with_fake_results() -> None:
    async def run() -> None:
        deps = MemoryDependencies()
        deps.fail = True
        runtime = ProductRuntime(deps)
        result = await runtime.start(
            Step5Request(
                kind="validate",
                profile=deps.input.profile,
                idea=deps.input.idea.model_copy(
                    update={
                        "text": "A sufficiently detailed scope describing students needing portable offline schedules"
                    }
                ),
            )
        )
        await runtime.tasks[result.run_id]
        saved = deps.records[result.run_id]
        assert saved.status == "failed" and not saved.results

    asyncio.run(run())


@pytest.mark.parametrize("action", ["get", "cancel"])
def test_completion_racing_with_status_or_cancel_keeps_terminal_result(action: str) -> None:
    async def check() -> None:
        deps = MemoryDependencies()
        request = Step5Request(kind="validate", profile=deps.input.profile, idea=deps.input.idea)
        run = ProductRun(
            run_id=uuid4(),
            user_id=request.profile.user_id,
            kind="validate",
            request=request,
            status="scoring",
            created_at="fixture",
            updated_at="fixture",
        )
        terminal = run.model_copy(deep=True)
        terminal.status = "completed"
        await deps.save(terminal)
        initial_read = True
        original = deps.load

        async def stale_first_read(run_id: UUID, user_id: UUID) -> ProductRun | None:
            nonlocal initial_read
            if initial_read:
                initial_read = False
                return run.model_copy(deep=True)
            return await original(run_id, user_id)

        deps.load = stale_first_read  # type: ignore[method-assign]
        runtime = ProductRuntime(deps)
        result = await (
            runtime.get(run.run_id, run.user_id)
            if action == "get"
            else runtime.cancel(run.run_id, run.user_id)
        )
        assert result is not None and result.status == "completed" and result.error is None
        assert deps.records[run.run_id].status == "completed"

    asyncio.run(check())


def test_four_agents_six_dimensions_and_no_mock_acceptance() -> None:
    data = decision_input()
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content)
        calls.append(body["dimension"])
        score = next(
            value for value in data.scores if value.dimension == body["dimension"]
        ).model_copy(update={"rubric_version": body["rubric_version"]})
        return httpx.Response(200, json=score.model_dump(mode="json"))

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="http://fixture"
        ) as client:
            result = await assess(
                ValidationInput(profile=data.profile, idea=data.idea, evidence=data.evidence),
                client,
            )
        assert (
            len(calls) == 6
            and len(set(calls)) == 6
            and not any(score.mock for score in result.scores)
        )

    asyncio.run(run())


def test_validation_failure_cancels_remaining_model_requests() -> None:
    data = decision_input()

    async def run() -> None:
        started = 0
        cancelled = 0
        agents_ready = asyncio.Event()
        parked = asyncio.Event()

        async def handler(request: httpx.Request) -> httpx.Response:
            nonlocal started, cancelled
            started += 1
            if started == 4:
                agents_ready.set()
            if b'"dimension":"demand_pain"' in request.content:
                await agents_ready.wait()
                return httpx.Response(503)
            try:
                await parked.wait()
            except asyncio.CancelledError:
                cancelled += 1
                raise
            return httpx.Response(200)

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="http://fixture"
        ) as client:
            body = ValidationInput(profile=data.profile, idea=data.idea, evidence=data.evidence)
            with pytest.raises(httpx.HTTPStatusError):
                await asyncio.wait_for(assess(body, client), timeout=2)
        assert cancelled == 3

    asyncio.run(run())


def test_duplicate_documents_and_platform_diversity() -> None:
    data = decision_input()
    copy = data.evidence.cards[0].model_copy(
        update={"id": "mirror", "url": "https://mirror.example/item"}
    )
    assert len(independent_cards([*data.evidence.cards, copy])) == 3
    selected = select_evidence(data.evidence.items, data.evidence.cards, 2)
    assert len({e.source for e in selected}) == 2
    assert all(
        e.quote == next(c.text for c in data.evidence.cards if c.id == e.card_id) for e in selected
    )


def test_scoring_keeps_relevant_retrieval_order_before_platform_diversity() -> None:
    data = decision_input()
    items = data.evidence.items
    # The third, lower-ranked platform can be unrelated to the idea. M9 must
    # retain the two highest-ranked independent documents from one platform.
    same_platform = items[1].model_copy(
        update={"source": items[0].source, "card_id": data.evidence.cards[1].id}
    )
    selected = select_evidence(
        [items[0], same_platform, items[2]], data.evidence.cards, 2,
        prefer_diversity=False,
    )
    assert [item.evidence_id for item in selected] == [items[0].evidence_id, items[1].evidence_id]


def test_bounded_debate_and_unsupported_objection_ignored() -> None:
    data = decision_input()
    candidate = Candidate(
        title="Offline planner",
        target_users="Students",
        problem=data.evidence.items[0].quote,
        solution="Export a schedule",
        differentiation="Portable output",
        assumptions="Demand requires testing",
        evidence_ids=["doc_0#c0"],
    )
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(request.content)
        calls.append(body["task"])
        if body["task"] == "skeptic":
            return httpx.Response(
                200,
                json={
                    "candidate": None,
                    "objection": {
                        "dimension": "risk",
                        "claim": "Invented risk",
                        "evidence_id": "doc_0#c0",
                        "quote": "Invented unsafe claim",
                    },
                    "model": "controlled-fixture",
                },
            )
        return httpx.Response(
            200,
            json={
                "candidate": candidate.model_dump(),
                "objection": None,
                "model": "controlled-fixture",
            },
        )

    async def run() -> None:
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handler), base_url="http://fixture"
        ) as client:
            result = await brainstorm(
                IdeasInput(
                    context=ModelContext(
                        profile=data.profile,
                        idea=data.idea,
                        evidence=data.evidence.items,
                        features={},
                    ),
                    candidates=1,
                ),
                client,
            )
        assert len(result.candidates) == 1 and result.rounds == 1 and not result.objections
        assert calls == ["ideator", "gap_analyst", "skeptic"]

    asyncio.run(run())
