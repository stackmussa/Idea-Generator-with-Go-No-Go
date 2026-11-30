import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from services.knowledge_base.repository import PostgresCards
from shared.api import configure_api, error_response
from shared.evidence import SearchRequest, SearchResponse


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
    def search(body: SearchRequest, request: Request) -> SearchResponse:
        with Session(request.app.state.engine) as session:
            return PostgresCards(session).search(body)

    return app


app = create_app()
