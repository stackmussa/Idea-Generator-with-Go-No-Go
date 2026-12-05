"""Bounded M13 records derived from durable workflow data."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import Field

from shared.contracts import Contract


class TraceEntry(Contract):
    sequence: int = Field(ge=1)
    agent: str = Field(min_length=1, max_length=64)
    kind: Literal["start", "complete", "failure", "tool_call", "model_call", "retry", "fallback"]
    status: Literal["running", "completed", "failed"]
    at: datetime
    latency_ms: int | None = Field(default=None, ge=0)
    model: str | None = None
    provider: str | None = None
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    cost_usd: float | None = Field(default=None, ge=0)
    error: str | None = Field(default=None, max_length=160)


class BudgetReport(Contract):
    token_limit: int = Field(ge=0)
    tool_call_limit: int = Field(ge=0)
    step_limit: int = Field(ge=0)
    cost_limit_usd: float = Field(ge=0)
    measured_input_tokens: int | None = None
    measured_output_tokens: int | None = None
    measured_cost_usd: float | None = None
    reserved_tokens: int = Field(default=0, ge=0)
    reserved_cost_usd: float = Field(default=0, ge=0)
    tool_calls: int = Field(default=0, ge=0)
    steps: int = Field(default=0, ge=0)
    remaining_tool_calls: int | None = None
    remaining_steps: int | None = None
    remaining_tokens: int | None = None
    remaining_cost_usd: float | None = None
    accounting_status: Literal["measured", "partial", "unavailable"] = "unavailable"


class TraceReport(Contract):
    run_id: UUID
    status: str
    current_agent: str | None
    progress: float = Field(ge=0, le=1)
    entries: list[TraceEntry]
    budget: BudgetReport
    reconstruction: Literal["stored_events_only"] = "stored_events_only"


class MetricReport(Contract):
    run_id: UUID
    model_output_validity: float | None = None
    citation_validity: float | None = None
    abstention_rate: float | None = None
    scoring_performance: float | None = None
    latency_ms: int | None = None
    measured_cost_usd: float | None = None
    retries: int
    fallbacks: int
    drift: Literal["insufficient_data"] = "insufficient_data"


def report(run: object) -> TraceReport:
    """Read persisted facts only. No model or tool call is made on replay."""
    from shared.decision import ProductRun

    value = ProductRun.model_validate(run)
    entries = value.trace
    active = entries[-1].agent if entries and entries[-1].status == "running" else None
    if value.status in {"completed", "failed", "cancelled"}:
        active = None
    progress = min(1.0, len(value.events) / 7)
    if value.status == "completed":
        progress = 1.0
    budget = value.usage.model_copy(update={
        "remaining_tool_calls": max(0, value.usage.tool_call_limit - value.usage.tool_calls),
        "remaining_steps": max(0, value.usage.step_limit - value.usage.steps),
    })
    return TraceReport(run_id=value.run_id, status=value.status, current_agent=active,
                       progress=progress, entries=entries, budget=budget)


def metrics(run: object) -> MetricReport:
    from shared.decision import ProductRun

    value = ProductRun.model_validate(run)
    scores = [score for result in value.results for score in result.snapshot.scores]
    abstentions = sum(score.abstained for score in scores)
    elapsed = None
    if value.status in {"completed", "failed", "cancelled"}:
        elapsed = max(0, round((datetime.fromisoformat(value.updated_at) -
                                datetime.fromisoformat(value.created_at)).total_seconds() * 1000))
    return MetricReport(run_id=value.run_id,
                        abstention_rate=abstentions / len(scores) if scores else None,
                        latency_ms=elapsed, measured_cost_usd=value.usage.measured_cost_usd,
                        retries=sum(x.kind == "retry" for x in value.trace),
                        fallbacks=sum(x.kind == "fallback" for x in value.trace))
