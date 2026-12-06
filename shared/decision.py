"""Step 5 contracts: model judgments are inputs, never final decisions."""

from datetime import date
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from shared.contracts import Contract, IdeaInput, StudentProfileResponse
from shared.agentops import BudgetReport, ModelAttempt, TraceEntry
from shared.evidence import EvidenceItem, IdeaCard
from shared.scoring import Dimension, DimensionScore

Number = Annotated[float, Field(allow_inf_nan=False)]
VerdictLabel = Literal["GO", "PIVOT", "NO-GO", "INSUFFICIENT_EVIDENCE"]
DIMENSIONS: tuple[Dimension, ...] = (
    "demand_pain",
    "competition",
    "differentiation",
    "feasibility",
    "risk",
    "learning",
)


class EvidenceSnapshot(Contract):
    items: Annotated[list[EvidenceItem], Field(max_length=20)]
    cards: Annotated[list[IdeaCard], Field(max_length=20)]
    corpus_revision: str
    as_of: date

    @model_validator(mode="after")
    def verify_citations(self) -> "EvidenceSnapshot":
        from shared.text import chunks

        cards = {card.id: card for card in self.cards}
        if len(cards) != len(self.cards) or len({e.evidence_id for e in self.items}) != len(
            self.items
        ):
            raise ValueError("Duplicate cards or chunks")
        for item in self.items:
            card = cards.get(item.card_id)
            if card is None or card.synthetic or item.synthetic or card.published_at > self.as_of:
                raise ValueError("Only dated real canonical cards may support a decision")
            parts = chunks(card.text)
            index = int(item.evidence_id.rsplit("#c", 1)[1])
            if (
                index >= len(parts)
                or item.quote != parts[index]
                or item.url != card.url
                or item.source != card.source
            ):
                raise ValueError("Citation is not the exact canonical source chunk")
        return self


class GateInputs(Contract):
    independent_sources: Annotated[int, Field(ge=0, le=20)]
    platforms: Annotated[list[str], Field(max_length=20)]
    source_ids: Annotated[list[str], Field(max_length=20)]
    estimated_hours: Annotated[Number, Field(ge=0, le=100000)] | None
    effort_basis: str
    risk_blocker: str | None
    risk_assessed: bool
    duplicate_product: str | None
    duplicate_assessed: bool
    evidence_ids: list[str]
    policy_version: str

    @model_validator(mode="after")
    def counts(self) -> "GateInputs":
        if self.independent_sources != len(set(self.source_ids)):
            raise ValueError("Independent source identities must be unique and counted exactly")
        if len(set(self.platforms)) != len(self.platforms):
            raise ValueError("Duplicate platforms")
        return self


class Objection(Contract):
    dimension: Dimension
    claim: Annotated[str, Field(min_length=1, max_length=1000)]
    evidence_id: str
    quote: Annotated[str, Field(min_length=1, max_length=2000)]


class DecisionInput(Contract):
    profile: StudentProfileResponse
    idea: IdeaInput
    evidence: EvidenceSnapshot
    gates: GateInputs
    scores: Annotated[list[DimensionScore], Field(min_length=6, max_length=6)]
    model_attempts: list[ModelAttempt] = Field(default_factory=list)
    objections: Annotated[list[Objection], Field(max_length=12)] = Field(default_factory=list)

    @model_validator(mode="after")
    def complete_and_grounded(self) -> "DecisionInput":
        from shared.grounding import independent_cards

        if {score.dimension for score in self.scores} != set(DIMENSIONS):
            raise ValueError("Exactly one of each dimension is required")
        permitted = {item.evidence_id for item in self.evidence.items if not item.synthetic}
        if any(not set(score.evidence_ids) <= permitted for score in self.scores):
            raise ValueError("Scores must cite supplied non-synthetic evidence")
        if not set(self.gates.evidence_ids) <= permitted:
            raise ValueError("Gate evidence is not in the snapshot")
        if not set(self.gates.source_ids) <= {
            item.card_id for item in self.evidence.items if not item.synthetic
        }:
            raise ValueError("Gate source identities are not in the snapshot")
        if not set(self.gates.platforms) <= {
            item.source for item in self.evidence.items if not item.synthetic
        }:
            raise ValueError("Gate platforms are not in the snapshot")
        referenced = {item.card_id for item in self.evidence.items}
        sources = independent_cards([c for c in self.evidence.cards if c.id in referenced])
        if set(self.gates.source_ids) != {card.id for card in sources}:
            raise ValueError("Source count must be computed from deduplicated canonical documents")
        if set(self.gates.platforms) != {card.source for card in sources}:
            raise ValueError("Platforms must come from independent canonical documents")
        excerpts = {item.evidence_id: item.quote for item in self.evidence.items}
        for score in self.scores:
            for fact in score.gate_facts:
                if (
                    fact.evidence_id not in score.evidence_ids
                    or fact.evidence_id not in excerpts
                    or fact.quote not in excerpts[fact.evidence_id]
                    or fact.value not in fact.quote
                ):
                    raise ValueError("Gate facts must be extractive and bound to scored citations")
        if (
            self.gates.risk_assessed or self.gates.duplicate_assessed
        ) and not self.gates.evidence_ids:
            raise ValueError("Assessed gates require provenance")
        return self


class GateResult(Contract):
    name: Literal["evidence", "feasibility", "risk", "duplicate"]
    status: Literal["pass", "fail", "unknown", "not_assessed"]
    reason: str


class SensitivityCase(Contract):
    change: str
    verdict: VerdictLabel
    score: Number | None


class Projection(Contract):
    dimension: Dimension
    from_score: Number
    to_score: Number
    projected_score: Number
    change: str
    hypothetical: Literal[True] = True


class Decision(Contract):
    verdict: VerdictLabel
    score: Number | None
    confidence: Annotated[Number, Field(ge=0, le=1)]
    stability: Literal["STABLE", "BORDERLINE", "NOT_ASSESSED"]
    gates: list[GateResult]
    scores: list[DimensionScore]
    original_scores: list[DimensionScore]
    adjustments: list[Objection]
    weights: dict[str, Number]
    thresholds: dict[str, Number]
    weakest_dimension: Dimension | None
    reason: str
    sensitivity: list[SensitivityCase]
    what_would_make_go: list[Projection]
    versions: dict[str, str]


class ModelContext(Contract):
    profile: StudentProfileResponse
    idea: IdeaInput
    evidence: Annotated[list[EvidenceItem], Field(max_length=12)]
    features: dict[str, Number]


class BaseScoreRequest(ModelContext):
    dimension: Dimension
    rubric_version: str


class Candidate(Contract):
    title: Annotated[str, Field(min_length=1, max_length=160)]
    target_users: Annotated[str, Field(min_length=1, max_length=500)]
    problem: Annotated[str, Field(min_length=1, max_length=1000)]
    solution: Annotated[str, Field(min_length=1, max_length=1000)]
    differentiation: Annotated[str, Field(min_length=1, max_length=1000)]
    assumptions: Annotated[str, Field(min_length=1, max_length=1000)]
    evidence_ids: Annotated[list[str], Field(min_length=1, max_length=6)]

    def idea(self) -> IdeaInput:
        return IdeaInput(
            title=self.title,
            text="\n".join(
                [
                    self.target_users,
                    self.problem,
                    self.solution,
                    self.differentiation,
                    self.assumptions,
                ]
            ),
            source="generated",
        )


class ModelTask(Contract):
    task: Literal["ideator", "gap_analyst", "skeptic"]
    context: ModelContext
    candidate: Candidate | None = None
    round: Annotated[int, Field(ge=1, le=3)] = 1


class ModelTaskResult(Contract):
    candidate: Candidate | None = None
    objection: Objection | None = None
    model: str = ""
    model_attempts: list[ModelAttempt] = Field(default_factory=list)


class EvaluatedIdea(Contract):
    idea_id: UUID
    version: Annotated[int, Field(ge=1)]
    run_id: UUID
    title: str
    text: str
    decision: Decision
    snapshot: DecisionInput


class Step5Request(Contract):
    kind: Literal["discover", "validate", "whatif"]
    profile: StudentProfileResponse
    idea: IdeaInput | None = None
    idea_id: UUID | None = None
    query: Annotated[str, Field(max_length=500)] = ""
    clarification: Annotated[str, Field(max_length=2000)] = ""
    baseline_version: int | None = None

    @model_validator(mode="after")
    def valid_operation(self) -> "Step5Request":
        if self.kind != "discover" and self.idea is None:
            raise ValueError("Validation and what-if require idea text")
        if self.kind == "whatif" and (
            self.idea_id is None or self.baseline_version is None or self.baseline_version < 1
        ):
            raise ValueError("What-if requires an owned baseline idea/version")
        if self.kind == "discover" and (self.idea_id is not None or self.idea is not None):
            raise ValueError("Discovery creates new ideas")
        return self


class RunEvent(Contract):
    sequence: int
    stage: str
    message: str
    at: str


class BudgetApproval(Contract):
    approval_id: UUID
    user_id: UUID
    estimated_tokens: int = Field(ge=0)
    estimated_tool_calls: int = Field(ge=0)
    estimated_steps: int = Field(ge=0)
    estimated_cost_usd: float = Field(ge=0)
    approved: bool = False
    declined: bool = False
    expires_at: str


class ChallengeRecord(Contract):
    challenge_id: UUID
    idea_id: UUID
    version: int = Field(ge=1)
    question: str = Field(min_length=8, max_length=1000)
    objection: Objection
    status: Literal["defend", "reject", "insufficient_support"]
    evidence_ids: list[str]
    reviewed_decision: Decision | None = None
    at: str


class ProductRun(Contract):
    contract_version: Literal["step5.v1"] = "step5.v1"
    revision: int = Field(default=0, ge=0)
    run_id: UUID
    user_id: UUID
    kind: Literal["discover", "validate", "whatif"]
    status: Literal[
        "queued",
        "retrieving",
        "ideating",
        "debating",
        "scoring",
        "persisting",
        "awaiting_clarification",
        "awaiting_approval",
        "completed",
        "failed",
        "cancelled",
    ]
    request: Step5Request
    events: list[RunEvent] = Field(default_factory=list)
    results: list[EvaluatedIdea] = Field(default_factory=list)
    discarded: list[str] = Field(default_factory=list)
    question: str | None = None
    error: str | None = None
    budget_approval: BudgetApproval | None = None
    challenges: list[ChallengeRecord] = Field(default_factory=list, max_length=20)
    trace: list[TraceEntry] = Field(default_factory=list, max_length=200)
    usage: BudgetReport = Field(default_factory=lambda: BudgetReport(
        token_limit=6000, tool_call_limit=30, step_limit=15, cost_limit_usd=0.05))
    created_at: str
    updated_at: str

    @model_validator(mode="after")
    def ownership_and_sequence(self) -> "ProductRun":
        if self.user_id != self.request.profile.user_id or self.kind != self.request.kind:
            raise ValueError("Run owner/kind must match its authenticated request")
        if [e.sequence for e in self.events] != list(range(1, len(self.events) + 1)):
            raise ValueError("Run events must be contiguous and ordered")
        return self


class PersistEvaluation(Contract):
    user_id: UUID
    run_id: UUID
    idea: IdeaInput
    idea_id: UUID | None = None
    baseline_version: int | None = None
    append_version: bool = False
    snapshot: DecisionInput
    decision: Decision
