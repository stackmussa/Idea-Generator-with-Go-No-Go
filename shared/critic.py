"""Contracts for an owned challenge and its deterministic re-evaluation."""

from uuid import UUID
from typing import Literal

from pydantic import Field, model_validator

from shared.contracts import Contract
from shared.decision import Decision, Objection


class ChallengeRequest(Contract):
    challenge_id: UUID
    idea_id: UUID
    version: int = Field(ge=1)
    question: str = Field(min_length=8, max_length=1000)
    objection: Objection

    @model_validator(mode="after")
    def bounded_claim(self) -> "ChallengeRequest":
        if len(self.objection.claim.strip()) < 12 or len(self.objection.quote.strip()) < 12:
            raise ValueError("Challenge needs a substantive claim and exact excerpt")
        return self


class ChallengeResult(Contract):
    challenge_id: UUID
    run_id: UUID
    idea_id: UUID
    version: int
    status: Literal["defend", "reject", "insufficient_support"]
    evidence_ids: list[str]
    original_decision: Decision
    reviewed_decision: Decision | None = None
