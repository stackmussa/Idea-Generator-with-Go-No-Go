"""M10 score interface; a score response never contains a verdict."""

from typing import Annotated, Literal

from pydantic import Field, StringConstraints, model_validator

from shared.contracts import Contract, IdeaInput
from shared.agentops import ModelAttempt
from shared.evidence import EvidenceItem

Dimension = Literal[
    "demand_pain", "competition", "differentiation", "feasibility", "risk", "learning"
]
RubricVersion = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.@-]{1,80}$")]


class ScoredFact(Contract):
    kind: Literal["risk_blocker", "duplicate_product"]
    value: Annotated[str, Field(min_length=1, max_length=500)]
    evidence_id: str
    quote: Annotated[str, Field(min_length=12, max_length=2000)]


class ScoreRequest(Contract):
    dimension: Dimension
    rubric_version: RubricVersion
    idea: IdeaInput
    evidence: Annotated[list[EvidenceItem], Field(max_length=20)]

    @model_validator(mode="after")
    def unique_evidence(self) -> "ScoreRequest":
        ids = [item.evidence_id for item in self.evidence]
        if len(ids) != len(set(ids)):
            raise ValueError("Evidence IDs must be unique")
        return self


class DimensionScore(Contract):
    dimension: Dimension
    score: Annotated[float | None, Field(ge=0, le=5, allow_inf_nan=False)]
    confidence: Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
    evidence_ids: list[str]
    features: dict[str, float]
    reason: str
    rubric_version: RubricVersion
    model: str
    mock: bool
    abstained: bool
    gate_facts: Annotated[list[ScoredFact], Field(max_length=2)] = Field(default_factory=list)
    model_attempts: list[ModelAttempt] = Field(default_factory=list)

    @model_validator(mode="after")
    def require_citations_or_abstain(self) -> "DimensionScore":
        import math

        if any(not math.isfinite(value) for value in self.features.values()):
            raise ValueError("Computed features must be finite")
        if self.abstained:
            if (
                self.score is not None
                or self.confidence != 0
                or self.evidence_ids
                or self.gate_facts
            ):
                raise ValueError("An abstention has no score or citations and zero confidence")
        elif self.score is None or not self.evidence_ids:
            raise ValueError("A score requires citations")
        return self
