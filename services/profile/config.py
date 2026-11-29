"""Environment configuration; credentials never appear in representations."""

import os
from dataclasses import dataclass, field

from sqlalchemy import URL

from shared.contracts import CacheVersions


@dataclass(frozen=True)
class Settings:
    database_url: str | URL = field(repr=False)
    redis_url: str = field(default="redis://redis:6379/0", repr=False)
    session_ttl: int = 3600
    cache_ttl: int = 300
    auth_attempts: int = 10
    rubric_version: str = "v1"

    def __post_init__(self) -> None:
        if not 1 <= self.session_ttl <= 86400 or not 1 <= self.cache_ttl <= 3600:
            raise ValueError("Session/cache TTL is outside its allowed range")
        if not 1 <= self.auth_attempts <= 1000:
            raise ValueError("Invalid authentication rate limit")
        CacheVersions(profile_version=1, rubric_version=self.rubric_version)

    @classmethod
    def from_env(cls) -> "Settings":
        database_url: str | URL = os.environ.get("DATABASE_URL", "")
        if not database_url:
            password = os.environ.get("POSTGRES_PASSWORD")
            if not password:
                raise ValueError("POSTGRES_PASSWORD or DATABASE_URL is required")
            database_url = URL.create(
                "postgresql+psycopg",
                username=os.getenv("POSTGRES_USER", "idea_app"),
                password=password,
                host=os.getenv("POSTGRES_HOST", "postgres"),
                port=int(os.getenv("POSTGRES_PORT", "5432")),
                database=os.getenv("POSTGRES_DB", "idea_validator"),
            )
        return cls(
            database_url=database_url,
            redis_url=os.getenv("REDIS_URL", "redis://redis:6379/0"),
            session_ttl=int(os.getenv("SESSION_TTL_SECONDS", "3600")),
            cache_ttl=int(os.getenv("PROFILE_CACHE_TTL_SECONDS", "300")),
            auth_attempts=int(os.getenv("AUTH_ATTEMPTS_PER_MINUTE", "10")),
            rubric_version=os.getenv("RUBRIC_VERSION", "v1"),
        )
