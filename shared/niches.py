"""Additive M6/M7 contracts; observations are not market verdicts."""

from datetime import date
from typing import Annotated, Literal, Final

from pydantic import Field, StringConstraints, model_validator

from shared.contracts import Contract
from shared.evidence import CardID, EvidenceItem, IdeaCard, ShortText

RULES_VERSION: Final = "m7-rules-v1.1"

NicheID = Literal[
    "education",
    "developer_tools",
    "automation",
    "privacy_security",
    "data_analytics",
    "productivity",
    "accessibility",
    "commerce",
    "unclassified",
]


class CardPage(Contract):
    items: Annotated[list[IdeaCard], Field(max_length=200)]
    total: Annotated[int, Field(ge=0)]
    offset: Annotated[int, Field(ge=0)]
    revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]


class NicheRequest(Contract):
    as_of: Annotated[date | None, Field(ge=date(2000, 1, 1), le=date(2100, 12, 31))] = None
    months: Annotated[int, Field(strict=True, ge=6, le=36)] = 12
    source: ShortText | None = None
    niche: NicheID | None = None


class CardNiches(Contract):
    card_id: CardID
    content_hash: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    niches: Annotated[list[NicheID], Field(min_length=1, max_length=3)]


class NicheAssignments(Contract):
    revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    version: Literal["m7-rules-v1.1"] = RULES_VERSION
    source: ShortText | None = None
    assignments: Annotated[list[CardNiches], Field(max_length=20000)]


class MonthCount(Contract):
    month: Annotated[str, StringConstraints(pattern=r"^\d{4}-\d{2}$")]
    count: Annotated[int, Field(ge=0)]
    sources: dict[str, int]


class NicheTrend(Contract):
    label: Literal["rising", "flat", "saturated", "insufficient_data"]
    monthly: list[MonthCount]
    slope: Annotated[float, Field(allow_inf_nan=False)]
    recent_count: Annotated[int, Field(ge=0)]
    previous_count: Annotated[int, Field(ge=0)]
    growth: Annotated[float | None, Field(allow_inf_nan=False)]
    reason: str
    evidence: list[EvidenceItem]


class GapCandidate(Contract):
    id: str
    need: str
    opportunity: str
    status: Literal["single_observation", "recurring_observation"]
    evidence: Annotated[list[EvidenceItem], Field(min_length=1, max_length=5)]


class NicheGroup(Contract):
    id: NicheID
    name: str
    card_ids: Annotated[list[CardID], Field(max_length=20000)]
    count: Annotated[int, Field(ge=0)]
    trend: NicheTrend
    gaps: list[GapCandidate]

    @model_validator(mode="after")
    def citations_belong_to_group(self) -> "NicheGroup":
        ids = set(self.card_ids)
        if self.count != len(ids) or len(ids) != len(self.card_ids):
            raise ValueError("Group count must match unique member IDs")
        citations = [*self.trend.evidence, *(item for gap in self.gaps for item in gap.evidence)]
        if any(item.card_id not in ids or item.synthetic for item in citations):
            raise ValueError("Citations must reference real group members")
        return self


class NicheAnalysis(Contract):
    analysis_id: Annotated[str, StringConstraints(pattern=r"^analysis_[a-f0-9]{64}$")]
    version: Literal["m7-rules-v1.1"] = RULES_VERSION
    corpus_revision: Annotated[str, StringConstraints(pattern=r"^[a-f0-9]{64}$")]
    as_of: date
    months: int
    total_cards: int
    classified_cards: int
    excluded_synthetic: int
    excluded_future: int
    sources: dict[str, int]
    niches: list[NicheGroup]
    limitations: list[str]

    @model_validator(mode="after")
    def counts_agree(self) -> "NicheAnalysis":
        if self.total_cards < 0 or not 0 <= self.classified_cards <= self.total_cards:
            raise ValueError("Invalid corpus counts")
        if (
            any(n < 0 for n in self.sources.values())
            or sum(self.sources.values()) != self.total_cards
        ):
            raise ValueError("Source counts must cover the corpus")
        if len({group.id for group in self.niches}) != len(self.niches):
            raise ValueError("Niche IDs must be unique")
        if len({key for group in self.niches for key in group.card_ids}) > self.total_cards:
            raise ValueError("Niche membership exceeds the corpus")
        if any(len(group.trend.monthly) != self.months for group in self.niches):
            raise ValueError("Monthly series length disagrees with request")
        return self
