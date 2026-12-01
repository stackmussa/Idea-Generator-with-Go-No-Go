import asyncio
import os
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool
from sqlalchemy import Engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from services.niche_analyst.analysis import analyze
from services.niche_analyst.repository import KnowledgeCards
from services.niche_analyst.database import create_database
from services.niche_analyst.storage import AnalysisRow, save
from shared.api import configure_api, error_response
from shared.niches import NicheAnalysis, NicheRequest


def create_app(
    transport: httpx.AsyncBaseTransport | None = None, engine: Engine | None = None
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.engine = engine if engine is not None else create_database()
        async with httpx.AsyncClient(
            base_url=os.getenv("KNOWLEDGE_SERVICE_URL", "http://knowledge-live:8000"),
            timeout=3,
            transport=transport,
            trust_env=False,
            follow_redirects=False,
        ) as client:
            app.state.cards = KnowledgeCards(client)
            try:
                yield
            finally:
                if engine is None:
                    app.state.engine.dispose()

    app = FastAPI(title="M7 Niche and Trend Analyst", version="0.1.0", lifespan=lifespan)
    configure_api(app)

    @app.exception_handler(SQLAlchemyError)
    async def storage_error(request: Request, exc: SQLAlchemyError) -> JSONResponse:
        return error_response(request, 503, "dependency_unavailable", "Niche storage is not ready")

    def persist(request: Request, result: NicheAnalysis) -> NicheAnalysis:
        with Session(request.app.state.engine) as session:
            result = save(session, result)
            session.commit()
            return result

    def check_storage(request: Request) -> None:
        with Session(request.app.state.engine) as session:
            session.execute(select(AnalysisRow.id).limit(1))

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "niche-analyst"}

    @app.get("/ready", response_model=None)
    async def ready(request: Request) -> dict[str, str] | JSONResponse:
        try:
            await request.app.state.cards.page()
            await run_in_threadpool(check_storage, request)
            return {"status": "ready", "service": "niche-analyst"}
        except (httpx.HTTPError, ValueError):
            return error_response(
                request, 503, "dependency_unavailable", "Knowledge cards are not ready"
            )

    @app.post("/analyze", response_model=NicheAnalysis)
    async def analyze_route(body: NicheRequest, request: Request) -> NicheAnalysis | JSONResponse:
        try:
            async with asyncio.timeout(15):
                repository: KnowledgeCards = request.app.state.cards
                cards, revision = await repository.read(body.source)
                result = await run_in_threadpool(analyze, cards, body, revision)
                await repository.assign(cards, revision, body.source)
                return await run_in_threadpool(persist, request, result)
        except (httpx.HTTPError, ValueError, TimeoutError):
            return error_response(
                request, 503, "dependency_unavailable", "Niche analysis is not ready; retry later"
            )

    return app


app = create_app()
