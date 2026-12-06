"""Bounded M13 records derived from durable workflow data."""

from datetime import datetime
import os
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
    attempt_id: UUID | None = None
    valid_output: bool | None = None


class ModelAttempt(Contract):
    attempt_id: UUID
    provider: str
    model: str
    input_tokens: int | None = Field(default=None, ge=0)
    output_tokens: int | None = Field(default=None, ge=0)
    latency_ms: int = Field(ge=0)
    retry: bool = False
    fallback: bool = False
    valid_output: bool | None = None
    cost_usd: float | None = Field(default=None, ge=0)


class ModelUsageFailure(Exception):
    """A failed nested service call with the attempts observed before failure."""

    def __init__(self, attempts: list[ModelAttempt]) -> None:
        super().__init__("Nested model operation failed")
        self.attempts = attempts


def local_rates() -> tuple[float, float]:
    """Configured USD per million tokens; local inference defaults to zero API cost."""
    rates = (float(os.getenv("M10_INPUT_USD_PER_MILLION", "0")),
             float(os.getenv("M10_OUTPUT_USD_PER_MILLION", "0")))
    if any(rate < 0 for rate in rates):
        raise ValueError("Model token rates must be nonnegative")
    return rates


def local_cost(input_tokens: int | None, output_tokens: int | None) -> float | None:
    if input_tokens is None or output_tokens is None:
        return None
    input_rate, output_rate = local_rates()
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000


def hosted_cost(input_tokens: int | None, output_tokens: int | None) -> float | None:
    """Hosted cost is unavailable without both usage counters and configured rates."""
    if input_tokens is None or output_tokens is None:
        return None
    configured = (os.getenv("M5_INPUT_USD_PER_MILLION"),
                  os.getenv("M5_OUTPUT_USD_PER_MILLION"))
    if any(value is None for value in configured):
        return None
    input_rate, output_rate = (float(value) for value in configured if value is not None)
    if input_rate < 0 or output_rate < 0:
        raise ValueError("Hosted model token rates must be nonnegative")
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000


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

    def reserve(self, tokens: int, cost_usd: float = 0) -> None:
        """Reserve a hard upper bound before dispatch. Failed calls retain it."""
        if tokens < 0 or cost_usd < 0:
            raise ValueError("Budget reservation must be nonnegative")
        if self.reserved_tokens + tokens > self.token_limit:
            raise ValueError("Runtime token budget exhausted")
        if self.reserved_cost_usd + cost_usd > self.cost_limit_usd:
            raise ValueError("Runtime cost budget exhausted")
        self.reserved_tokens += tokens
        self.reserved_cost_usd += cost_usd

    def reconcile(self, reserved_tokens: int, actual_tokens: int | None,
                  reserved_cost_usd: float, actual_cost_usd: float | None) -> None:
        """Refund only when a complete trusted measurement is available."""
        if actual_tokens is not None:
            if not 0 <= actual_tokens <= reserved_tokens:
                raise ValueError("Measured usage exceeded reservation")
            self.reserved_tokens -= reserved_tokens - actual_tokens
        if actual_cost_usd is not None:
            if not 0 <= actual_cost_usd <= reserved_cost_usd:
                raise ValueError("Measured cost exceeded reservation")
            self.reserved_cost_usd -= reserved_cost_usd - actual_cost_usd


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


class EvaluationHistoryReport(Contract):
    evaluations: int
    scored_dimensions: int
    abstention_rate: float | None
    citation_id_validity: float | None
    scoring_performance: None = None
    drift_status: Literal["insufficient_data", "stable", "changed"]
    recent_abstention_rate: float | None = None
    prior_abstention_rate: float | None = None


def evaluation_history(evaluations: list[object]) -> EvaluationHistoryReport:
    """Use stored scoring snapshots. Drift is an abstention-rate signal only."""
    from shared.decision import EvaluatedIdea

    records = [EvaluatedIdea.model_validate(item) for item in evaluations]
    scores = [score for item in records for score in item.snapshot.scores]
    cited = [score for score in scores if not score.abstained]
    valid_ids = 0
    for item in records:
        allowed = {e.evidence_id for e in item.snapshot.evidence.items}
        valid_ids += sum(not score.abstained and bool(score.evidence_ids)
                         and set(score.evidence_ids) <= allowed
                         for score in item.snapshot.scores)
    recent = prior = None
    state: Literal["insufficient_data", "stable", "changed"] = "insufficient_data"
    if len(records) >= 20:
        halves = (records[:10], records[10:20])
        rates = []
        for half in halves:
            group = [score for item in half for score in item.snapshot.scores]
            rates.append(sum(score.abstained for score in group) / len(group) if group else None)
        recent, prior = rates
        if recent is not None and prior is not None:
            state = "changed" if abs(recent - prior) >= 0.2 else "stable"
    return EvaluationHistoryReport(
        evaluations=len(records), scored_dimensions=len(scores),
        abstention_rate=sum(score.abstained for score in scores) / len(scores) if scores else None,
        citation_id_validity=valid_ids / len(cited) if cited else None,
        drift_status=state, recent_abstention_rate=recent, prior_abstention_rate=prior)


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
        "remaining_tokens": max(0, value.usage.token_limit - value.usage.reserved_tokens),
        "remaining_cost_usd": max(0, value.usage.cost_limit_usd - value.usage.reserved_cost_usd),
        "remaining_tool_calls": max(0, value.usage.tool_call_limit - value.usage.tool_calls),
        "remaining_steps": max(0, value.usage.step_limit - value.usage.steps),
    })
    return TraceReport(run_id=value.run_id, status=value.status, current_agent=active,
                       progress=progress, entries=entries, budget=budget)


def metrics(run: object) -> MetricReport:
    from shared.decision import ProductRun

    value = ProductRun.model_validate(run)
    scores = [score for result in value.results for score in result.snapshot.scores]
    attempts = [entry for entry in value.trace if entry.attempt_id is not None]
    judged = [entry for entry in attempts if entry.valid_output is not None]
    supported = [score for score in scores if not score.abstained]
    valid_citations = 0
    for result in value.results:
        allowed = {item.evidence_id for item in result.snapshot.evidence.items}
        valid_citations += sum(bool(score.evidence_ids) and set(score.evidence_ids) <= allowed
                               for score in result.snapshot.scores if not score.abstained)
    abstentions = sum(score.abstained for score in scores)
    elapsed = None
    if value.status in {"completed", "failed", "cancelled"}:
        elapsed = max(0, round((datetime.fromisoformat(value.updated_at) -
                                datetime.fromisoformat(value.created_at)).total_seconds() * 1000))
    return MetricReport(run_id=value.run_id,
                        model_output_validity=sum(entry.valid_output is True for entry in judged)
                        / len(judged) if judged else None,
                        citation_validity=valid_citations / len(supported) if supported else None,
                        abstention_rate=abstentions / len(scores) if scores else None,
                        latency_ms=elapsed, measured_cost_usd=value.usage.measured_cost_usd,
                        retries=sum(x.kind == "retry" for x in value.trace),
                        fallbacks=sum(x.kind == "fallback" for x in value.trace))
