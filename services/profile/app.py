"""M2 application lifecycle and true database/cache readiness."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from services.profile.cache import RedisStore, Store
from services.profile.config import Settings
from services.profile.routes import Resources, resources, router
from services.profile.security import Passwords, ServiceError, Sessions
from services.profile.workflows import router as product_router
from shared.api import configure_api, error_response


def create_app(
    settings: Settings | None = None, engine: Engine | None = None, store: Store | None = None
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        config = settings or Settings.from_env()
        db = engine or create_engine(
            config.database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            pool_timeout=3,
            connect_args={"connect_timeout": 3, "options": "-c statement_timeout=5000"},
        )
        cache = store or RedisStore(config.redis_url)
        revision = ScriptDirectory.from_config(
            Config(str(Path(__file__).with_name("alembic.ini")))
        ).get_current_head()
        if revision is None:
            raise ValueError("A database migration head is required")
        app.state.resources = Resources(
            config,
            sessionmaker(db, expire_on_commit=False),
            cache,
            Passwords(),
            Sessions(cache, config.session_ttl),
            revision,
        )
        try:
            yield
        finally:
            if engine is None:
                db.dispose()
            if store is None:
                cache.close()

    app = FastAPI(title="Idea Generator Profile Service", version="0.1.0", lifespan=lifespan)
    configure_api(app)

    @app.exception_handler(ServiceError)
    async def domain_error(request: Request, exc: ServiceError) -> JSONResponse:
        response = error_response(request, exc.status, exc.code, exc.message)
        if exc.status == 401:
            response.headers["WWW-Authenticate"] = "Bearer"
        if exc.status == 429:
            response.headers["Retry-After"] = "60"
        return response

    async def dependency_error(request: Request, exc: Exception) -> JSONResponse:
        return error_response(
            request, 503, "dependency_unavailable", "Required service is not ready"
        )

    app.add_exception_handler(SQLAlchemyError, dependency_error)
    app.add_exception_handler(RedisError, dependency_error)

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "service": "profile"}

    @app.get("/ready")
    def ready(request: Request) -> dict[str, str]:
        r = resources(request)
        with r.factory() as db:
            if db.scalar(text("SELECT version_num FROM alembic_version")) != r.revision:
                raise ServiceError(503, "dependency_unavailable", "Database migration is required")
            db.execute(text("SELECT 1"))
        r.store.ping()
        return {"status": "ready", "service": "profile"}

    app.include_router(router)
    app.include_router(product_router)
    return app


app = create_app()
