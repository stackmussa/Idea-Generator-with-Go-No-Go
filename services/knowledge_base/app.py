import os
import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from sqlalchemy import select

from services.knowledge_base.repository import Card, PostgresCards
from shared.evidence import IdeaCard
from shared.api import configure_api, error_response
from shared.evidence import SearchRequest, SearchResponse
from shared.niches import CardPage, NicheAssignments
from services.knowledge_base.classifications import Classification, enrich
from shared.text import card_content_hash as content_hash


def create_app(
    engine: Engine | None = None, vector_transport: httpx.AsyncBaseTransport | None = None
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        if engine is None:
            # Use the same environment variable convention, not M2 private code.
            from sqlalchemy import URL

            url = URL.create(
                "postgresql+psycopg",
                host=os.getenv("POSTGRES_HOST", "postgres"),
                port=int(os.getenv("POSTGRES_PORT", "5432")),
                username=os.getenv("POSTGRES_USER", "idea_app"),
                password=os.environ["POSTGRES_PASSWORD"],
                database=os.getenv("POSTGRES_DB", "idea_validator"),
            )
            db = create_engine(url, pool_pre_ping=True, connect_args={"connect_timeout": 3})
        else:
            db = engine
        app.state.engine = db
        async with httpx.AsyncClient(
            base_url=os.getenv("VECTOR_STORE_URL", "http://qdrant:6333"),
            timeout=2,
            transport=vector_transport,
            trust_env=False,
        ) as client:
            app.state.vector = client
            try:
                yield
            finally:
                if engine is None:
                    db.dispose()

    app = FastAPI(title="M6 Knowledge Base", version="0.1.0", lifespan=lifespan)
    configure_api(app)
    index_lock = threading.Lock()
    indexes: dict[str, object] = {}
    mode = os.getenv("KNOWLEDGE_SEARCH_MODE", "basic")
    if mode not in {"basic", "hybrid"}:
        raise ValueError("Unknown retrieval mode")

    @app.exception_handler(SQLAlchemyError)
    async def db_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        return error_response(
            request, 503, "dependency_unavailable", "Knowledge storage is not ready"
        )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "knowledge-base"}

    @app.get("/ready")
    async def ready(request: Request) -> JSONResponse:
        db: Engine = request.app.state.engine
        with Session(db) as session:
            if db.dialect.name == "postgresql":
                session.execute(text("SELECT id FROM knowledge.cards LIMIT 1"))
            else:
                session.execute(text("SELECT id FROM cards LIMIT 1"))
        client: httpx.AsyncClient = request.app.state.vector
        try:
            if (await client.get("/readyz")).status_code == 200:
                return JSONResponse({"status": "ready", "service": "knowledge-base"})
        except httpx.HTTPError:
            pass
        return error_response(request, 503, "dependency_unavailable", "Vector store is not ready")

    @app.post("/search", response_model=SearchResponse)
    def search(body: SearchRequest, request: Request) -> SearchResponse | JSONResponse:
        with Session(request.app.state.engine) as session:
            if mode == "basic":
                return PostgresCards(session).search(body)
            from services.knowledge_base.retrieval import HybridIndex
            import hashlib

            cards = [
                IdeaCard.model_validate(row.payload)
                for row in session.scalars(select(Card).order_by(Card.id))
            ]
            cards = enrich(session, cards)
        if not cards:
            return SearchResponse(items=[], method="bm25_lsa_rrf_rerank_v1")
        key = hashlib.sha256(
            "".join(c.model_dump_json(exclude={"fetched_at"}) for c in cards).encode()
        ).hexdigest()
        try:
            with (
                index_lock,
                httpx.Client(
                    base_url=os.getenv("VECTOR_STORE_URL", "http://qdrant:6333"),
                    timeout=30,
                    trust_env=False,
                ) as vectors,
            ):
                candidate = indexes.get(key)
                if not isinstance(candidate, HybridIndex):
                    candidate = HybridIndex(cards)
                    candidate.publish(vectors)
                    indexes.clear()
                    indexes[key] = candidate
                return candidate.search(body, vectors)
        except (httpx.HTTPError, ValueError):
            return error_response(
                request, 503, "dependency_unavailable", "Search index is not ready"
            )

    @app.get("/cards", response_model=CardPage)
    def cards_page(
        request: Request,
        offset: int = Query(0, ge=0, le=20000),
        limit: int = Query(200, ge=1, le=200),
        source: str | None = Query(None, min_length=1, max_length=500),
    ) -> CardPage | JSONResponse:
        import hashlib

        with Session(request.app.state.engine) as session:
            rows = list(session.scalars(select(Card).order_by(Card.id).limit(20001)))
        if len(rows) > 20000:
            return error_response(
                request, 503, "dependency_unavailable", "Corpus exceeds the analysis bound"
            )
        cards = [IdeaCard.model_validate(row.payload) for row in rows]
        cards = [c for c in cards if not c.synthetic and (not source or c.source == source)]
        revision = hashlib.sha256(
            "\n".join(c.model_dump_json() for c in cards).encode()
        ).hexdigest()
        return CardPage(
            items=cards[offset : offset + limit], total=len(cards), offset=offset, revision=revision
        )

    @app.post("/classifications", response_model=None)
    def classifications(body: NicheAssignments, request: Request) -> dict[str, int] | JSONResponse:
        with Session(request.app.state.engine) as session:
            current = cards_page(request, 0, 200, body.source)
            if isinstance(current, JSONResponse):
                return current
            if current.revision != body.revision:
                return error_response(request, 409, "conflict", "Corpus changed; repeat analysis")
            ids = [assignment.card_id for assignment in body.assignments]
            if len(ids) != len(set(ids)) or len(ids) != current.total:
                return error_response(
                    request, 422, "validation_error", "Complete unique assignments required"
                )
            rows = {row.id: row for row in session.scalars(select(Card).where(Card.id.in_(ids)))}
            labels = {row.card_id: row for row in session.scalars(select(Classification))}
            for assignment in body.assignments:
                row = rows.get(assignment.card_id)
                if row is None:
                    return error_response(
                        request, 409, "conflict", "Corpus changed; repeat analysis"
                    )
                card = IdeaCard.model_validate(row.payload)
                if (
                    card.synthetic
                    or (body.source and card.source != body.source)
                    or content_hash(card) != assignment.content_hash
                ):
                    return error_response(
                        request, 409, "conflict", "Card content changed; repeat analysis"
                    )
                label = labels.get(card.id)
                if label is None:
                    label = Classification(card_id=card.id)
                    session.add(label)
                label.content_hash, label.version = assignment.content_hash, body.version
                label.niches = list(dict.fromkeys(assignment.niches))
            session.commit()
        return {"assigned": len(body.assignments)}

    @app.get("/stats")
    def stats(request: Request) -> dict[str, object]:
        from collections import Counter
        from datetime import UTC, datetime, timedelta

        with Session(request.app.state.engine) as session:
            cards = [IdeaCard.model_validate(row.payload) for row in session.scalars(select(Card))]
        live = [card for card in cards if not card.synthetic]
        cutoff = datetime.now(UTC) - timedelta(days=90)
        return {
            "mode": mode,
            "live_cards": len(live),
            "sources": dict(Counter(card.source for card in live)),
            "source_supplied_tag_coverage": dict(
                Counter(tag for card in live for tag in card.niche_tags)
            ),
            "synthetic_cards": len(cards) - len(live),
            "stale_fetched_over_90_days": sum(card.fetched_at < cutoff for card in live),
            "latest_fetch": max((card.fetched_at.isoformat() for card in live), default=None),
        }

    return app


app = create_app()
