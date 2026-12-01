"""Idempotent ingestion with URL/content dedupe and separate provenance."""

import hashlib
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from sqlalchemy import JSON, String, delete, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from services.knowledge_base.repository import Base, Card, PostgresCards
from services.knowledge_base.retrieval import chunks
from shared.evidence import IdeaCard


class Origin(Base):
    __tablename__ = "origins"
    key: Mapped[str] = mapped_column(String(80), primary_key=True)
    card_id: Mapped[str] = mapped_column(String(80), index=True)
    payload: Mapped[dict[str, object]] = mapped_column(JSON)


class Chunk(Base):
    __tablename__ = "chunks"
    id: Mapped[str] = mapped_column(String(100), primary_key=True)
    card_id: Mapped[str] = mapped_column(String(80), index=True)
    text: Mapped[str]


def canonical(url: str) -> str:
    parts = urlsplit(url)
    query = urlencode(
        sorted(
            (k, v)
            for k, v in parse_qsl(parts.query)
            if not k.casefold().startswith("utm_") and k not in {"ref", "fbclid"}
        )
    )
    return urlunsplit(
        (parts.scheme.lower(), parts.netloc.lower(), parts.path.rstrip("/"), query, "")
    )


def digest(text: str) -> str:
    # Do not merge distinct sources merely because their attribution matches.
    body = text.split("\nAttribution:")[0]
    return hashlib.sha256(" ".join(body.casefold().split()).encode()).hexdigest()


def ingest(db: Session, incoming: list[IdeaCard]) -> dict[str, int]:
    existing = [IdeaCard.model_validate(row.payload) for row in db.scalars(select(Card))]
    urls = {canonical(str(c.url)): c.id for c in existing}
    hashes = {digest(c.text): c.id for c in existing}
    result = {"inserted": 0, "updated": 0, "duplicates": 0}
    repo = PostgresCards(db)
    for c in incoming:
        if c.synthetic:
            raise ValueError("Live ingestion refuses synthetic records")
        target = urls.get(canonical(str(c.url))) or hashes.get(digest(c.text)) or c.id
        origin = db.get(Origin, c.id)
        if origin is None:
            origin = Origin(key=c.id, card_id=target, payload=c.model_dump(mode="json"))
            db.add(origin)
        else:
            origin.card_id, origin.payload = target, c.model_dump(mode="json")
        previous = db.get(Card, target)
        if target != c.id:
            result["duplicates"] += 1
            continue
        if previous and IdeaCard.model_validate(previous.payload).model_dump(
            exclude={"fetched_at"}
        ) == c.model_dump(exclude={"fetched_at"}):
            previous.payload = c.model_dump(mode="json")
            result["duplicates"] += 1
            continue
        result["updated" if previous else "inserted"] += 1
        repo.put(c)
        db.execute(delete(Chunk).where(Chunk.card_id == target))
        for i, quote in enumerate(chunks(c.text)):
            db.add(Chunk(id=f"{target}#c{i}", card_id=target, text=quote))
        urls[canonical(str(c.url))] = target
        hashes[digest(c.text)] = target
    db.flush()
    return result
