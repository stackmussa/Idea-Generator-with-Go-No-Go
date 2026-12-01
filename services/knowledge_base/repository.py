"""Postgres card storage and deterministic basic lexical retrieval."""

from datetime import UTC, datetime
from typing import Protocol

from sqlalchemy import JSON, MetaData, String, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from shared.evidence import EvidenceItem, IdeaCard, SearchRequest, SearchResponse


class Base(DeclarativeBase):
    metadata = MetaData(schema="knowledge")


class Card(Base):
    __tablename__ = "cards"
    id: Mapped[str] = mapped_column(String(80), primary_key=True)
    payload: Mapped[dict[str, object]] = mapped_column(JSON)


class CardRepository(Protocol):
    def search(self, query: SearchRequest) -> SearchResponse: ...


class PostgresCards:
    def __init__(self, db: Session) -> None:
        self.db = db

    def put(self, card: IdeaCard) -> None:
        row = self.db.get(Card, card.id)
        if row is None:
            self.db.add(Card(id=card.id, payload=card.model_dump(mode="json")))
        else:
            row.payload = card.model_dump(mode="json")
        self.db.flush()

    def search(self, query: SearchRequest) -> SearchResponse:
        # Bounded foundation search over a small explicit corpus, not a scalable
        # production retrieval strategy or a claim of hybrid/vector retrieval.
        rows = self.db.scalars(select(Card).order_by(Card.id).limit(1000))
        tokens = set(query.query.casefold().split())
        ranked: list[tuple[int, IdeaCard]] = []
        cards = [IdeaCard.model_validate(row.payload) for row in rows]
        if query.niche:
            from services.knowledge_base.classifications import enrich

            cards = enrich(self.db, cards)
        for card in cards:
            if query.source and query.source != card.source:
                continue
            if query.niche and query.niche not in card.niche_tags:
                continue
            if query.since and card.published_at < query.since:
                continue
            text = f"{card.name} {card.summary} {card.problem} {card.text}".casefold()
            score = sum(token in text for token in tokens)
            if score:
                ranked.append((score, card))
        ranked.sort(key=lambda item: (-item[0], item[1].id))
        now = datetime.now(UTC)
        return SearchResponse(
            items=[
                EvidenceItem(
                    evidence_id=f"{c.id}#c0",
                    card_id=c.id,
                    quote=c.text[:2000],
                    source=c.source,
                    url=c.url,
                    retrieved_at=now,
                    synthetic=c.synthetic,
                )
                for _, c in ranked[: query.limit]
            ]
        )
