"""Versioned derived M7 labels kept separately from public source tags."""

from sqlalchemy import JSON, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from services.knowledge_base.repository import Base
from shared.evidence import IdeaCard
from shared.niches import RULES_VERSION
from shared.text import card_content_hash as content_hash


class Classification(Base):
    __tablename__ = "classifications"
    card_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64))
    version: Mapped[str] = mapped_column(String(40))
    niches: Mapped[list[str]] = mapped_column(JSON)


def enrich(db: Session, cards: list[IdeaCard]) -> list[IdeaCard]:
    labels = {row.card_id: row for row in db.scalars(select(Classification))}
    result = []
    for card in cards:
        label = labels.get(card.id)
        if label and label.version == RULES_VERSION and label.content_hash == content_hash(card):
            card = card.model_copy(
                update={"niche_tags": list(dict.fromkeys([*card.niche_tags, *label.niches]))}
            )
        result.append(card)
    return result
