"""Shared Step 3 acceptance against actual gateway/M7/M6/PostgreSQL services."""

import os
import secrets
from datetime import UTC, date, datetime
from uuid import UUID, uuid4

import httpx
import pytest
from pydantic import HttpUrl
from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session

from services.knowledge_base.classifications import Classification
from services.knowledge_base.ingest import Chunk, Origin, ingest
from services.knowledge_base.repository import Card
from services.niche_analyst.storage import AnalysisRow, Membership, MonthRow, NicheRow
from services.profile.models import Profile, User
from shared.evidence import IdeaCard
from shared.niches import NicheAnalysis
from shared.text import chunks

pytestmark = pytest.mark.skipif(
    not os.getenv("NICHE_GATEWAY_URL"), reason="Step 3 stack not configured"
)


def assert_lineage(result: NicheAnalysis, cards: dict[str, IdeaCard]) -> None:
    for group in result.niches:
        assert group.count == len(group.card_ids) and set(group.card_ids) <= cards.keys()
        for point in group.trend.monthly:
            expected = [
                cards[key]
                for key in group.card_ids
                if cards[key].published_at.strftime("%Y-%m") == point.month
            ]
            assert point.count == len(expected)
            assert sum(point.sources.values()) == point.count
        for item in [*group.trend.evidence, *(e for gap in group.gaps for e in gap.evidence)]:
            card = cards[item.card_id]
            index = int(item.evidence_id.rsplit("#c", 1)[1])
            assert item.quote == chunks(card.text)[index]
            assert item.url == card.url and item.source == card.source and not item.synthetic


def run_acceptance(source: str | None, minimum: int = 0) -> None:
    engine = create_engine(os.environ["TEST_DATABASE_URL"])
    user_id: UUID | None = None
    fixture_ids: list[str] = []
    analysis_id: str | None = None
    with httpx.Client(base_url=os.environ["NICHE_GATEWAY_URL"], timeout=30) as client:
        try:
            if source:
                fixture_ids = [f"joint_{uuid4().hex}" for _ in range(6)]
                records = [
                    IdeaCard(
                        id=key,
                        name="Student planning",
                        summary="Students report missing offline features",
                        problem="unverified",
                        customer="unverified",
                        source=source,
                        niche_tags=[],
                        url=HttpUrl(f"https://example.com/{key}"),
                            published_at=date(2026, i + 6, 1),
                        fetched_at=datetime.now(UTC),
                        text=f"Students report missing offline features. Test record {key}",
                    )
                    for i, key in enumerate(fixture_ids)
                ]
                with Session(engine) as db:
                    assert ingest(db, records)["inserted"] == 6
                    db.commit()
            credentials = {
                "email": f"joint-step3-{uuid4().hex}@example.com",
                "password": (secrets.token_urlsafe(24) + "!"),
            }
            registered = client.post("/auth/register", json=credentials)
            assert registered.status_code == 201
            user_id = UUID(registered.json()["id"])
            logged_in = client.post("/auth/login", json=credentials)
            assert logged_in.status_code == 200
            client.headers["Authorization"] = "Bearer " + logged_in.json()["access_token"]
            assert (
                client.put(
                    "/profile",
                    json={
                        "skills": ["Python", "React", "SQL", "Git", "Problem solving"],
                        "hours_per_week": 10,
                        "weeks_available": 12,
                        "team_size": 2,
                        "compute": "laptop",
                        "goal": "course_project",
                        "interests": ["education"],
                    },
                ).status_code
                == 200
            )
            request: dict[str, object] = {"as_of": "2026-12-01", "months": 12}
            if source:
                request["source"] = source
            response = client.post("/niches/analyze", json=request)
            assert response.status_code == 200, response.text[:500]
            result = NicheAnalysis.model_validate(response.json())
            analysis_id = result.analysis_id
            with Session(engine) as db:
                corpus = {
                    row.id: IdeaCard.model_validate(row.payload)
                    for row in db.scalars(select(Card))
                    if not row.payload.get("synthetic")
                    and (not source or row.payload["source"] == source)
                }
                saved = db.get(AnalysisRow, analysis_id)
                assert saved is not None and saved.payload == result.model_dump(mode="json")
                members = list(
                    db.scalars(select(Membership).where(Membership.analysis_id == analysis_id))
                )
                assert len(members) == sum(group.count for group in result.niches)
            assert_lineage(result, corpus)
            assert result.total_cards >= minimum
            if source:
                assert result.total_cards == 6
                education = next(group for group in result.niches if group.id == "education")
                assert education.trend.label == "flat"
                assert education.gaps and education.gaps[0].status == "recurring_observation"
            else:
                assert len(result.sources) >= 3
            repeated = client.post("/niches/analyze", json=request)
            assert repeated.status_code == 200 and repeated.json() == response.json()
            assert (
                client.post(
                    "/niches/analyze", json=request, headers={"Authorization": "Bearer invalid"}
                ).status_code
                == 401
            )
            assert client.post("/auth/logout").status_code == 204
        finally:
            with Session(engine) as db:
                # Delete only this test's records; retain the real corpus/analysis.
                if source and analysis_id:
                    for model in [Membership, MonthRow, NicheRow]:
                        db.execute(delete(model).where(model.analysis_id == analysis_id))
                    db.execute(delete(AnalysisRow).where(AnalysisRow.id == analysis_id))
                if fixture_ids:
                    for model in [Classification, Chunk, Origin]:
                        db.execute(delete(model).where(model.card_id.in_(fixture_ids)))
                    db.execute(delete(Card).where(Card.id.in_(fixture_ids)))
                if user_id:
                    db.execute(delete(Profile).where(Profile.user_id == user_id))
                    db.execute(delete(User).where(User.id == user_id))
                db.commit()
            engine.dispose()


def test_joint_citation_trend_storage_and_auth_acceptance() -> None:
    run_acceptance("step3-test-" + uuid4().hex)


@pytest.mark.skipif(
    not os.getenv("STEP3_REAL_CORPUS"), reason="explicit live corpus acceptance not requested"
)
def test_joint_acceptance_on_collected_real_evidence() -> None:
    run_acceptance(None, minimum=1500)
