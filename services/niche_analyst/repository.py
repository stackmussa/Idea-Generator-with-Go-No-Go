"""M6 HTTP boundary: bounded, stable and validated corpus pagination."""

import httpx

from shared.evidence import IdeaCard
from shared.niches import CardPage, CardNiches, NicheAssignments
from shared.text import card_content_hash
from services.niche_analyst.analysis import classify


class KnowledgeCards:
    def __init__(self, client: httpx.AsyncClient) -> None:
        self.client = client

    async def assign(self, cards: list[IdeaCard], revision: str, source: str | None) -> None:
        body = NicheAssignments(
            revision=revision,
            source=source,
            assignments=[
                CardNiches(
                    card_id=card.id, content_hash=card_content_hash(card), niches=classify(card)
                )
                for card in cards
            ],
        )
        response = await self.client.post("/classifications", json=body.model_dump(mode="json"))
        response.raise_for_status()
        if response.json() != {"assigned": len(cards)}:
            raise ValueError("M6 did not accept complete assignments")

    async def page(self, offset: int = 0, source: str | None = None) -> CardPage:
        params: dict[str, str | int] = {"offset": offset, "limit": 200}
        if source:
            params["source"] = source
        response = await self.client.get("/cards", params=params)
        response.raise_for_status()
        page = CardPage.model_validate(response.json())
        if page.offset != offset or page.total > 20000:
            raise ValueError("Invalid corpus page")
        return page

    async def read(self, source: str | None = None) -> tuple[list[IdeaCard], str]:
        cards: list[IdeaCard] = []
        revision: str | None = None
        total: int | None = None
        for _ in range(101):
            page = await self.page(len(cards), source)
            if revision is not None and (revision != page.revision or total != page.total):
                raise ValueError("Corpus changed while reading; repeat the analysis")
            revision, total = page.revision, page.total
            if any(c.synthetic or (source and c.source != source) for c in page.items):
                raise ValueError("M6 violated the live corpus contract")
            cards.extend(page.items)
            if len({c.id for c in cards}) != len(cards) or len(cards) > total:
                raise ValueError("Duplicate or excess cards in corpus pages")
            if len(cards) == total:
                return cards, revision
            if not page.items:
                raise ValueError("Corpus paging stopped early")
        raise ValueError("Corpus paging exceeded the analysis bound")
