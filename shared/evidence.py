"""Initial card and evidence contracts from Project_Guide.pdf section 2."""

from datetime import date
from typing import Annotated

from pydantic import AwareDatetime, Field, HttpUrl, StringConstraints, model_validator

from shared.contracts import Contract

CardID = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,80}$")]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class IdeaCard(Contract):
    id: CardID
    name: ShortText
    summary: ShortText
    problem: ShortText
    customer: ShortText
    niche_tags: Annotated[list[ShortText], Field(max_length=20)]
    stage: ShortText = "unknown"
    funding_usd: Annotated[int | None, Field(strict=True, ge=0)] = None
    source: ShortText
    url: HttpUrl
    published_at: date
    fetched_at: AwareDatetime
    text: Annotated[str, StringConstraints(min_length=1, max_length=20000)]
    synthetic: bool = False


class EvidenceItem(Contract):
    evidence_id: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_-]{1,80}#c[0-9]+$")]
    card_id: CardID
    quote: Annotated[str, StringConstraints(min_length=1, max_length=20000)]
    source: ShortText
    url: HttpUrl
    retrieved_at: AwareDatetime
    synthetic: bool = False

    @model_validator(mode="after")
    def citation_matches_card(self) -> "EvidenceItem":
        if self.evidence_id.split("#")[0] != self.card_id:
            raise ValueError("Evidence ID must refer to its card")
        return self


class SearchRequest(Contract):
    query: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
    source: ShortText | None = None
    niche: ShortText | None = None
    since: date | None = None
    limit: Annotated[int, Field(strict=True, ge=1, le=20)] = 5


class SearchResponse(Contract):
    items: list[EvidenceItem]
    method: str = "basic_lexical"
