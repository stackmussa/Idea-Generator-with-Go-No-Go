"""Real dependency checks; only run when explicit test URLs are supplied."""

import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from services.profile.cache import RedisStore
from services.profile.repository import Repository
from services.profile.security import ServiceError, Sessions, session_key
from shared.contracts import IdeaInput, StudentProfileInput


@pytest.mark.skipif(not os.getenv("TEST_REDIS_URL"), reason="TEST_REDIS_URL not configured")
def test_real_redis_session_ttl_revocation_and_atomic_limits() -> None:
    store = RedisStore(os.environ["TEST_REDIS_URL"])
    sessions = Sessions(store, 60)
    token = sessions.create(uuid4()).access_token
    key = session_key(token)
    rate_key = "test_m2_rate:" + uuid4().hex
    try:
        assert 0 < store.client.ttl(key) <= 60
        assert token not in (store.get(key) or "")
        assert sessions.resolve(token)
        assert store.allow(rate_key, 1, 60)
        assert not store.allow(rate_key, 1, 60)
        assert 0 < store.client.ttl(rate_key) <= 60
        sessions.revoke(token)
        with pytest.raises(ServiceError):
            sessions.resolve(token)
    finally:
        store.delete(key)
        store.delete(rate_key)
        store.close()


@pytest.mark.skipif(not os.getenv("TEST_DATABASE_URL"), reason="TEST_DATABASE_URL not configured")
def test_postgres_serializes_profile_and_idea_versions(engine: Engine) -> None:
    data = StudentProfileInput(
        skills=["Python", "React", "SQL", "Git", "Problem solving"],
        hours_per_week=10,
        weeks_available=12,
        team_size=2,
        compute="laptop",
        goal="course_project",
    )
    with Session(engine) as db:
        repo = Repository(db)
        user = repo.create_user("concurrent@example.com", "test-only-hash")
        user_id = user.id
        repo.put_profile(user_id, data)
        idea_id = repo.create_idea(user_id, IdeaInput(title="Idea", text="Version one")).id
        db.commit()

    def update(number: int) -> tuple[int, int]:
        with Session(engine) as db:
            repo = Repository(db)
            profile = repo.put_profile(user_id, data.model_copy(update={"hours_per_week": number}))
            idea = repo.append_version(user_id, idea_id, f"Version {number}")
            assert idea is not None
            result = (profile.version, idea.version)
            db.commit()
            return result

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(update, [20, 30])) == [(2, 2), (3, 3)]
