"""Teacher judgment fields and strict conversion to the existing M10 contract."""

from typing import Any

import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from jobs.training.label_dataset import MODEL, validate
from jobs.training.rubric_consistency import check_rubric_consistency


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    evidence_id: str
    quote: Annotated[str, Field(min_length=12)]


class SupportingFact(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fact_id: Annotated[str, Field(min_length=1)]
    evidence_id: str
    quote: Annotated[str, Field(min_length=12)]
    statement: Annotated[str, Field(min_length=12)]
    requirement_status: Literal["mandatory", "optional", "context"]


class RubricCondition(BaseModel):
    model_config = ConfigDict(extra="forbid")
    condition: str
    supported: bool
    fact_ids: list[str]


class ProfileCheck(BaseModel):
    model_config = ConfigDict(extra="forbid")
    hours_total: int
    team_size: int
    compute: str


class TeacherJudgment(BaseModel):
    model_config = ConfigDict(extra="forbid")
    score: int | None = Field(ge=0, le=5)
    confidence: float = Field(ge=0, le=1, allow_inf_nan=False)
    evidence_ids: list[str]
    reason: Annotated[str, Field(min_length=12)]
    abstained: bool
    supporting_quotes: list[Quote]
    evidence_relevant: bool
    relevance_reason: Annotated[str, Field(min_length=12)]


class CompetitionJudgment(TeacherJudgment):
    """Evidence-backed conditions for numerical Competition labels."""

    supporting_facts: list[SupportingFact]
    rubric_conditions: list[RubricCondition]


class FeasibilityJudgment(CompetitionJudgment):
    """Feasibility also requires a check against the supplied student profile."""

    profile_check: ProfileCheck


AUDIT_FIELDS = ("supporting_facts", "rubric_conditions", "profile_check")


def decode_teacher_response(row: dict[str, Any], raw: str) -> tuple[TeacherJudgment, dict[str, Any]]:
    """Ignore only nonapplicable audit extras; never supply missing M10 fields."""
    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("teacher response must be a JSON object")
    audited = row["dimension"] in ("competition", "feasibility") and data.get("score") is not None
    ignored = []
    if not audited:
        for field in AUDIT_FIELDS:
            if field in data:
                ignored.append(field)
                data.pop(field)
    model: type[TeacherJudgment] = (
        CompetitionJudgment if row["dimension"] == "competition" else FeasibilityJudgment)
    if not audited:
        model = TeacherJudgment
    return model.model_validate(data), {"ignored_nonapplicable_audit_fields": ignored}


def parse_teacher_response_with_audit(
    row: dict[str, Any], raw: str
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    """Validate M10 and rubric conditions; return label plus explicit normalization log."""
    judgment, normalization = decode_teacher_response(row, raw)
    result = {
        "dimension": row["dimension"],
        "score": judgment.score,
        "confidence": judgment.confidence,
        "evidence_ids": judgment.evidence_ids,
        "features": {},
        "reason": judgment.reason,
        "rubric_version": row["rubric_version"],
        "model": MODEL,
        "mock": False,
        "abstained": judgment.abstained,
        "gate_facts": [],
        "supporting_quotes": [q.model_dump() for q in judgment.supporting_quotes],
        "evidence_relevant": judgment.evidence_relevant,
        "relevance_reason": judgment.relevance_reason,
    }
    validate(row, result)
    check_rubric_consistency(row, judgment)
    audit = (
        {field: getattr(judgment, field) for field in AUDIT_FIELDS if hasattr(judgment, field)}
        if isinstance(judgment, CompetitionJudgment)
        else {}
    )
    return (
        result,
        {
            k: (
                v.model_dump()
                if hasattr(v, "model_dump")
                else [item.model_dump() for item in v]
                if isinstance(v, list)
                else v
            )
            for k, v in audit.items()
        },
        normalization,
    )


def parse_teacher_response(row: dict[str, Any], raw: str) -> dict[str, Any]:
    """Compatibility wrapper for existing callers that need only the M10 label."""
    return parse_teacher_response_with_audit(row, raw)[0]
