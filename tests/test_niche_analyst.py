from datetime import UTC, date, datetime

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import HttpUrl, ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from services.knowledge_base.app import create_app as knowledge_app
from services.knowledge_base.repository import Base, PostgresCards
from services.niche_analyst.analysis import analyze, classify, trend
from services.niche_analyst.app import create_app
from shared.evidence import IdeaCard
from shared.niches import NicheAnalysis, NicheRequest
from shared.text import chunks
from services.niche_analyst.storage import Base as NicheBase


def memory_database():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {"knowledge": None, "niche_analysis": None}},
    )
    NicheBase.metadata.create_all(engine)
    return engine


def card(
    key: str, published: date = date(2026, 10, 1), text: str = "Students need offline study tools"
) -> IdeaCard:
    return IdeaCard(
        id=key,
        name="Public project",
        summary=text[:500],
        problem="unverified",
        customer="unverified",
        niche_tags=[],
        source="github",
        url=HttpUrl(f"https://example.com/{key}"),
        published_at=published,
        fetched_at=datetime(2026, 11, 1, tzinfo=UTC),
        text=text,
    )


def history(before: int, after: int) -> list[IdeaCard]:
    return [
        card(f"m{m}_{i}", date(2026, m, 1))
        for m in range(5, 11)
        for i in range(before if m < 8 else after)
    ]


def test_explainable_multilabel_classification_and_unknown() -> None:
    assert "education" in classify(card("study"))
    assert set(classify(card("tools", text="Accessible developer automation for education"))) <= {
        "education",
        "accessibility",
        "developer_tools",
        "automation",
    }
    assert len(classify(card("tools", text="Accessible developer automation for education"))) <= 3
    assert classify(card("unknown", text="An unrelated public record")) == ["unclassified"]
    assert "developer_tools" in classify(card("cpp", text="C++ templates and Python libraries"))


@pytest.mark.parametrize(
    "before,after,label", [(1, 2, "rising"), (2, 2, "flat"), (12, 12, "saturated")]
)
def test_monthly_trend_thresholds(before: int, after: int, label: str) -> None:
    result = trend(history(before, after), date(2026, 11, 30), 12)
    assert result.label == label
    assert result.previous_count == before * 3 and result.recent_count == after * 3
    assert result.monthly[0].month == "2025-11" and result.monthly[-1].month == "2026-10"
    assert sum(point.count for point in result.monthly) == 3 * (before + after)
    if label == "rising":
        assert result.slope > 0


def test_current_month_zero_baseline_and_future_are_not_fake_trends() -> None:
    rows = [
        card("current", date(2026, 11, 1)),
        card("future", date(2027, 1, 1)),
        card("mock").model_copy(update={"synthetic": True}),
    ]
    result = analyze(rows, NicheRequest(as_of=date(2026, 11, 30)), "a" * 64)
    assert (
        result.total_cards == 1 and result.excluded_future == 1 and result.excluded_synthetic == 1
    )
    assert all(group.trend.label == "insufficient_data" for group in result.niches)
    assert all(sum(point.count for point in group.trend.monthly) == 0 for group in result.niches)
    assert trend([], date(2026, 1, 1), 6).growth is None


def test_gap_and_trend_citations_resolve_to_exact_real_chunks() -> None:
    rows = history(1, 2) + [
        card("need1", text="Study tools have no offline support."),
        card("need2", text="Students report missing offline features."),
        card("positive", text="Study tools are not too expensive."),
    ]
    result = analyze(rows, NicheRequest(as_of=date(2026, 11, 30), niche="education"), "b" * 64)
    group = result.niches[0]
    assert len(group.gaps) == 1 and group.gaps[0].need == "offline access"
    assert group.gaps[0].status == "recurring_observation"
    lookup = {c.id: c for c in rows}
    for evidence in [*group.trend.evidence, *(e for gap in group.gaps for e in gap.evidence)]:
        row = lookup[evidence.card_id]
        n = int(evidence.evidence_id.rsplit("#c", 1)[1])
        assert evidence.quote == chunks(row.text)[n]
        assert evidence.url == row.url and evidence.source == row.source and not evidence.synthetic
    payload = result.model_dump(mode="json")
    payload["niches"][0]["gaps"][0]["evidence"][0]["card_id"] = "invented"
    payload["niches"][0]["gaps"][0]["evidence"][0]["evidence_id"] = "invented#c0"
    with pytest.raises(ValidationError):
        NicheAnalysis.model_validate(payload)


def test_empty_and_source_filters_do_not_fabricate_opportunities() -> None:
    result = analyze([card("one")], NicheRequest(source="absent"), "c" * 64)
    assert result.total_cards == 0 and result.niches == []


def test_card_pages_and_m7_share_the_real_contract() -> None:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        execution_options={"schema_translate_map": {"knowledge": None}},
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        repo = PostgresCards(db)
        repo.put(card("one"))
        repo.put(card("mock").model_copy(update={"synthetic": True}))
        db.commit()
    with TestClient(knowledge_app(engine)) as kb:
        assert kb.get("/cards?limit=201").status_code == 422
        first = kb.get("/cards?limit=1").json()
        assert first["total"] == 1 and first["items"][0]["id"] == "one"

        def upstream(request: httpx.Request) -> httpx.Response:
            import json

            if request.method == "POST":
                response = kb.post(request.url.path, json=json.loads(request.content))
            else:
                response = kb.get(str(request.url.path) + "?" + request.url.query.decode())
            return httpx.Response(response.status_code, json=response.json())

        with TestClient(create_app(httpx.MockTransport(upstream), memory_database())) as service:
            assert service.get("/health").status_code == 200
            assert service.get("/ready").status_code == 200
            response = service.post("/analyze", json={"as_of": "2026-11-30"})
            assert response.status_code == 200
            result = NicheAnalysis.model_validate(response.json())
            assert result.corpus_revision == first["revision"] and result.total_cards == 1
            assigned = kb.post("/search", json={"query": "study", "niche": "education"})
            assert assigned.status_code == 200 and assigned.json()["items"][0]["card_id"] == "one"
            repeated = service.post("/analyze", json={"as_of": "2026-11-30"})
            assert repeated.json() == response.json()
            assert service.post("/analyze", json={"months": 2}).status_code == 422
            assert service.post("/analyze", json={"as_of": "0001-01-01"}).status_code == 422
            assert service.post("/analyze", json={"unknown": True}).status_code == 422
        with Session(engine) as db:
            PostgresCards(db).put(card("one", text="An unrelated record"))
            db.commit()
        assert (
            kb.post("/search", json={"query": "record", "niche": "education"}).json()["items"] == []
        )
        stale = kb.post("/classifications", json={"revision": first["revision"], "assignments": []})
        assert stale.status_code == 409


def test_analysis_storage_preserves_membership_and_monthly_history() -> None:
    from sqlalchemy import func, select
    from services.niche_analyst.storage import AnalysisRow, Membership, MonthRow, NicheRow, save

    engine = memory_database()
    result = analyze(history(1, 2), NicheRequest(as_of=date(2026, 11, 30)), "a" * 64)
    with Session(engine) as session:
        save(session, result)
        session.commit()
        session.expire_all()
        assert save(session, result).analysis_id == result.analysis_id
        assert session.scalar(select(func.count()).select_from(AnalysisRow)) == 1
        assert session.scalar(select(func.count()).select_from(NicheRow)) == len(result.niches)
        assert session.scalar(select(func.count()).select_from(Membership)) == sum(
            g.count for g in result.niches
        )
        assert session.scalar(select(func.count()).select_from(MonthRow)) == len(result.niches) * 12


def test_changed_corpus_and_unavailable_m6_fail_safely() -> None:
    def changed(request: httpx.Request) -> httpx.Response:
        offset = int(request.url.params.get("offset", "0"))
        return httpx.Response(
            200,
            json={
                "offset": offset,
                "total": 2,
                "revision": ("a" if offset == 0 else "b") * 64,
                "items": [card(str(offset)).model_dump(mode="json")],
            },
        )

    with TestClient(create_app(httpx.MockTransport(changed), memory_database())) as service:
        response = service.post("/analyze", json={})
        assert response.status_code == 503 and "revision" not in response.text
    with TestClient(
        create_app(httpx.MockTransport(lambda request: httpx.Response(503)), memory_database())
    ) as service:
        assert service.get("/ready").status_code == 503
        assert service.post("/analyze", json={}).status_code == 503
