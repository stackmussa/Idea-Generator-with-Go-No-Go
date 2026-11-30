from datetime import UTC, date, datetime
from pathlib import Path

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from services.knowledge_base.app import create_app
from services.knowledge_base.repository import Base, PostgresCards
from shared.evidence import EvidenceItem, IdeaCard, SearchRequest


def card(card_id: str = "card_demo", source: str = "synthetic-demo") -> IdeaCard:
    return IdeaCard(
        id=card_id,
        name="Study helper",
        summary="Synthetic study project",
        problem="Study plans",
        customer="Students",
        niche_tags=["education"],
        source=source,
        url="https://example.com/demo",
        published_at=date(2026, 1, 1),
        fetched_at=datetime.now(UTC),
        text="Synthetic study plan evidence",
        synthetic=True,
    )


def test_storage_is_repeatable_retrieval_is_attributable_and_filtered(tmp_path: Path) -> None:
    engine = create_engine(
        f"sqlite:///{tmp_path / 'kb.db'}",
        execution_options={"schema_translate_map": {"knowledge": None}},
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        repo = PostgresCards(session)
        repo.put(card())
        repo.put(card())
        repo.put(card("card_other", "other"))
        session.commit()
    with Session(engine) as session:
        repo = PostgresCards(session)
        found = repo.search(
            SearchRequest(query="study", source="synthetic-demo", niche="education")
        )
        assert len(found.items) == 1
        assert found.items[0].evidence_id == "card_demo#c0"
        assert found.items[0].synthetic and str(found.items[0].url) == "https://example.com/demo"
        assert repo.search(SearchRequest(query="study", since=date(2027, 1, 1))).items == []
        assert repo.search(SearchRequest(query="missing")).items == []
    with TestClient(
        create_app(engine, httpx.MockTransport(lambda r: httpx.Response(200)))
    ) as client:
        assert client.get("/ready").status_code == 200
        assert client.post("/search", json={"query": "study", "limit": 1}).status_code == 200
        assert client.post("/search", json={"query": "", "limit": 100}).status_code == 422
    with TestClient(
        create_app(engine, httpx.MockTransport(lambda r: httpx.Response(500)))
    ) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/ready").status_code == 503
    engine.dispose()


def test_evidence_cannot_cite_a_different_card() -> None:
    with pytest.raises(ValidationError):
        EvidenceItem(
            evidence_id="one#c0",
            card_id="two",
            quote="quote",
            source="demo",
            url="https://example.com",
            retrieved_at=datetime.now(UTC),
        )
