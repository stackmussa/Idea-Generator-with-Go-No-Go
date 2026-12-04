"""Step 2 workflow contracts; deliberately no product verdict or agent budget."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, StringConstraints, model_validator

from shared.contracts import Contract, IdeaInput, StudentProfileResponse
from shared.evidence import EvidenceItem
from shared.scoring import DimensionScore

QueryText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
RunStatus = Literal["queued", "fetching", "retrieving", "scoring", "completed", "failed"]


class DiscoverRequest(Contract):
    niche: QueryText | None = None


class ValidateRequest(Contract):
    idea: IdeaInput
    idea_id: UUID | None = None


class WorkflowInput(Contract):
    kind: Literal["discover", "validate"]
    profile: StudentProfileResponse
    query: QueryText
    idea: IdeaInput | None = None

    @model_validator(mode="after")
    def validate_requires_idea(self) -> "WorkflowInput":
        if self.kind == "validate" and self.idea is None:
            raise ValueError("Validate requires an idea")
        return self


class FoundationResult(Contract):
    stage: Literal["step2_foundation"] = "step2_foundation"
    mock: Literal[True] = True
    kind: Literal["discover", "validate"]
    evidence: list[EvidenceItem]
    scores: list[DimensionScore]
    tool_mock: bool
    note: str = "Synthetic/mock integration only. No generated idea or final verdict."


class RunAccepted(Contract):
    run_id: UUID
    status: Literal["queued"] = "queued"


class RunRecord(Contract):
    run_id: UUID
    user_id: UUID
    kind: Literal["discover", "validate"]
    status: RunStatus
    created_at: AwareDatetime
    updated_at: AwareDatetime
    result: FoundationResult | None = None
    error: str | None = None

    @model_validator(mode="after")
    def result_follows_status(self) -> "RunRecord":
        if (self.status == "completed") != (self.result is not None):
            raise ValueError("Only completed runs contain a result")
        if (self.status == "failed") != (self.error is not None):
            raise ValueError("Only failed runs contain an error")
        return self
