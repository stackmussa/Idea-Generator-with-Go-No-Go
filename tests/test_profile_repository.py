"""Migrations and persistence are exercised independently of HTTP/auth."""

from uuid import uuid4

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, inspect
from sqlalchemy.orm import Session

from services.profile.models import User
from services.profile.repository import Repository
from shared.contracts import IdeaInput, StudentProfileInput
from tests.helpers import migrate


def test_migration_matches_models_and_is_repeatable(engine: Engine) -> None:
    migrate(engine)
    assert {"users", "profiles", "ideas", "idea_versions"} <= set(inspect(engine).get_table_names())
    config = Config("services/profile/alembic.ini")
    with engine.begin() as connection:
        config.attributes["connection"] = connection
        command.check(config)


def test_profile_persists_and_versions_updates(engine: Engine) -> None:
    profile = StudentProfileInput(
        skills=["Python", "React", "SQL", "Git", "Problem solving"],
        hours_per_week=10,
        weeks_available=12,
        team_size=2,
        compute="laptop",
        goal="course_project",
    )
    with Session(engine) as db:
        repo = Repository(db)
        user = repo.create_user("u@example.com", "test-only-hash")
        user_id = user.id
        assert repo.put_profile(user_id, profile).version == 1
        db.commit()
    with Session(engine) as db:
        repo = Repository(db)
        assert (
            repo.put_profile(user_id, profile.model_copy(update={"hours_per_week": 20})).version
            == 2
        )
        db.commit()
    with Session(engine) as db:
        stored = Repository(db).profile(user_id)
        assert stored is not None and stored.hours_per_week == 20


def test_idea_versions_are_immutable_and_owner_scoped(engine: Engine) -> None:
    with Session(engine) as db:
        repo = Repository(db)
        user = repo.create_user("u@example.com", "test-only-hash")
        idea = repo.create_idea(user.id, IdeaInput(title="Study helper", text="First draft"))
        assert repo.append_version(uuid4(), idea.id, "not allowed") is None
        added = repo.append_version(user.id, idea.id, "Second draft")
        assert added is not None and added.version == 2
        db.commit()
        assert [v.text for v in repo.versions(idea.id)] == ["First draft", "Second draft"]
        assert repo.ideas(uuid4(), 20, 0) == []


def test_failed_transaction_does_not_save_user(engine: Engine) -> None:
    with Session(engine) as db:
        Repository(db).create_user("rollback@example.com", "test-only-hash")
        db.rollback()
    with Session(engine) as db:
        assert db.query(User).count() == 0
