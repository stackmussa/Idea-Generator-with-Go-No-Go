"""M13 reports only persisted facts and never reconstructs by inference."""

import asyncio
from datetime import UTC, datetime
from uuid import uuid4

import httpx
import pytest

from services.orchestrator.product import ProductDependencies, ProductRuntime
from services.validation.app import ValidationInput
from shared.agentops import BudgetReport, ModelAttempt, TraceEntry, evaluation_history, metrics, report
from shared.contracts import IdeaInput, StudentProfileResponse
from shared.decision import ProductRun, Step5Request
from tests.test_step5_workflow import MemoryDependencies


def sample_run() -> ProductRun:
    user = uuid4()
    profile = StudentProfileResponse(
        user_id=user, profile_version=1, updated_at=datetime.now(UTC),
        skills=["Python"], hours_per_week=8, weeks_available=12,
        team_size=1, compute="laptop", goal="course_project", interests=["research"],
    )
    request = Step5Request(kind="validate", profile=profile,
                           idea=IdeaInput(title="Research tool", text="A tool to organize student research evidence."))
    stamp = datetime.now(UTC).isoformat()
    return ProductRun(run_id=uuid4(), user_id=user, kind="validate", status="scoring",
                      request=request, created_at=stamp, updated_at=stamp,
                      usage=BudgetReport(token_limit=6000, tool_call_limit=30,
                                         step_limit=15, cost_limit_usd=0.05))


def test_reconstruction_and_missing_measurements() -> None:
    run = sample_run()
    run.trace.append(TraceEntry(sequence=1, agent="M9 validation", kind="model_call",
                                status="running", at=datetime.now(UTC)))
    saved = ProductRun.model_validate_json(run.model_dump_json())
    detail = report(saved)
    assert detail.current_agent == "M9 validation"
    assert detail.budget.measured_input_tokens is None
    assert detail.budget.measured_cost_usd is None
    assert detail.budget.accounting_status == "unavailable"
    assert detail.reconstruction == "stored_events_only"
    evaluation = metrics(saved)
    assert evaluation.drift == "insufficient_data"
    assert evaluation.abstention_rate is None
    assert evaluation.model_output_validity is None


def test_reservation_reconciliation_and_exhaustion() -> None:
    budget = BudgetReport(token_limit=100, tool_call_limit=2, step_limit=2,
                          cost_limit_usd=.01)
    budget.reserve(80, .008)
    with pytest.raises(ValueError):
        budget.reserve(21)
    with pytest.raises(ValueError):
        budget.reserve(1, .003)
    budget.reconcile(80, 20, .008, .002)
    assert budget.reserved_tokens == 20 and budget.reserved_cost_usd == .002
    budget.reserve(80, .008)
    with pytest.raises(ValueError):
        budget.reconcile(80, 81, .008, .002)


def test_m3_records_nested_attempts_once_and_reconciles() -> None:
    class Controlled(MemoryDependencies):
        async def assess(self, request: ValidationInput):
            value = await super().assess(request)
            value.model_attempts = [ModelAttempt(
                attempt_id=uuid4(), provider="ollama", model="fixture-qwen",
                input_tokens=100, output_tokens=20, latency_ms=8,
                valid_output=True, cost_usd=0)]
            return value

    async def exercise():
        deps = Controlled()
        runtime = ProductRuntime(deps)
        request = Step5Request(kind="validate", profile=deps.input.profile,
            idea=deps.input.idea.model_copy(update={
                "text": "A detailed offline planner for university students to export study schedules"}))
        started = await runtime.start(request)
        await runtime.tasks[started.run_id]
        saved = deps.records[started.run_id]
        assert saved.status == "completed"
        attempts = [entry for entry in saved.trace if entry.attempt_id]
        assert len(attempts) == 1 and attempts[0].provider == "ollama"
        assert saved.usage.reserved_tokens == 120
        assert saved.usage.measured_input_tokens == 100
        assert saved.usage.measured_output_tokens == 20
        assert saved.usage.accounting_status == "measured"
        assert metrics(saved).model_output_validity == 1
        await runtime.close()

    asyncio.run(exercise())


def test_failed_model_call_keeps_reservation_and_records_known_attempt() -> None:
    known = ModelAttempt(attempt_id=uuid4(), provider="ollama", model="fixture-qwen",
                         input_tokens=None, output_tokens=None, latency_ms=4,
                         retry=True, valid_output=False)

    class Controlled(MemoryDependencies):
        async def assess(self, _request: ValidationInput):
            request = httpx.Request("POST", "http://validation/assess")
            response = httpx.Response(503, request=request, json={
                "model_attempts": [known.model_dump(mode="json")]})
            raise httpx.HTTPStatusError("Controlled model failure", request=request,
                                        response=response)

    async def exercise():
        deps = Controlled()
        runtime = ProductRuntime(deps)
        request = Step5Request(kind="validate", profile=deps.input.profile,
            idea=deps.input.idea.model_copy(update={
                "text": "A detailed offline planner for university students to export study schedules"}))
        started = await runtime.start(request)
        await runtime.tasks[started.run_id]
        saved = deps.records[started.run_id]
        assert saved.status == "failed"
        assert saved.usage.reserved_tokens == 12 * (2048 + 256)
        assert saved.usage.accounting_status == "partial"
        assert [entry.attempt_id for entry in saved.trace if entry.attempt_id] == [known.attempt_id]
        assert saved.usage.measured_input_tokens is None
        await runtime.close()

    asyncio.run(exercise())


def test_evaluation_history_uses_stored_snapshots_only() -> None:
    assert evaluation_history([]).drift_status == "insufficient_data"
    source = MemoryDependencies().input
    from services.verdict_engine.engine import decide
    from shared.decision import EvaluatedIdea

    records = [EvaluatedIdea(idea_id=uuid4(), version=1, run_id=uuid4(),
                title=source.idea.title, text=source.idea.text,
                decision=decide(source), snapshot=source.model_copy(deep=True))
               for _ in range(20)]
    for item in records[:10]:
        for score in item.snapshot.scores:
            score.abstained = True
            score.score = None
            score.confidence = 0
            score.evidence_ids = []
    summary = evaluation_history([item.model_dump(mode="json") for item in records])
    assert summary.evaluations == 20 and summary.scored_dimensions == 120
    assert summary.drift_status == "changed"
    assert summary.recent_abstention_rate == 1
    assert summary.prior_abstention_rate == 0
    assert summary.scoring_performance is None


def test_provider_ceiling_requires_bounded_local_configuration(monkeypatch) -> None:
    monkeypatch.setenv("M10_INPUT_USD_PER_MILLION", "0")
    monkeypatch.setenv("M10_OUTPUT_USD_PER_MILLION", "0")
    async def exercise():
        async def respond(request: httpx.Request):
            return httpx.Response(200, json={"provider": "ollama", "context": 2048,
                "max_new_tokens": 256, "hosted_fallback_enabled": False,
                "token_rates_usd_per_million": [0, 0]})

        async with httpx.AsyncClient(base_url="http://scorer",
                                     transport=httpx.MockTransport(respond)) as client:
            await ProductDependencies({"scorer": client}).verify_model_ceiling()

        async def unbounded(_request: httpx.Request):
            return httpx.Response(200, json={"provider": "ollama", "context": 4096,
                "max_new_tokens": 256, "hosted_fallback_enabled": False,
                "token_rates_usd_per_million": [0, 0]})

        async with httpx.AsyncClient(base_url="http://scorer",
                                     transport=httpx.MockTransport(unbounded)) as client:
            with pytest.raises(ValueError, match="ceiling"):
                await ProductDependencies({"scorer": client}).verify_model_ceiling()

    asyncio.run(exercise())


def test_hosted_fallback_is_rejected_before_workflow_is_saved(monkeypatch) -> None:
    monkeypatch.setenv("HOSTED_FALLBACK_ENABLED", "true")

    async def exercise():
        deps = MemoryDependencies()
        runtime = ProductRuntime(deps)
        request = Step5Request(kind="validate", profile=deps.input.profile,
            idea=deps.input.idea)
        with pytest.raises(RuntimeError, match="cost ceiling"):
            await runtime.start(request)
        assert not deps.records and not runtime.tasks

    asyncio.run(exercise())
