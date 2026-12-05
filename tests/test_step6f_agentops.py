"""M13 reports only persisted facts and never reconstructs by inference."""

from datetime import UTC, datetime
from uuid import uuid4

from shared.agentops import BudgetReport, TraceEntry, metrics, report
from shared.contracts import IdeaInput, StudentProfileResponse
from shared.decision import ProductRun, Step5Request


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
