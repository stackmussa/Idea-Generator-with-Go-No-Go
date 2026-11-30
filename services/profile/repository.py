"""Scoped database queries; transaction commit/rollback belongs to services."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from services.profile.models import Idea, IdeaVersion, Profile, User, now_utc
from shared.contracts import IdeaInput, StudentProfileInput


class Repository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def user_by_email(self, email: str) -> User | None:
        return self.db.scalar(select(User).where(User.email == email))

    def user(self, user_id: UUID) -> User | None:
        return self.db.get(User, user_id)

    def create_user(self, email: str, password_hash: str) -> User:
        user = User(email=email, password_hash=password_hash)
        self.db.add(user)
        self.db.flush()
        return user

    def profile_version(self, user_id: UUID) -> int | None:
        return self.db.scalar(select(Profile.version).where(Profile.user_id == user_id))

    def profile(self, user_id: UUID) -> Profile | None:
        return self.db.get(Profile, user_id)

    def put_profile(self, user_id: UUID, data: StudentProfileInput) -> Profile:
        self.db.execute(select(User.id).where(User.id == user_id).with_for_update())
        profile = self.profile(user_id)
        if profile is None:
            profile = Profile(user_id=user_id, **data.model_dump(), version=1)
            self.db.add(profile)
        else:
            for key, value in data.model_dump().items():
                setattr(profile, key, value)
            profile.version += 1
            profile.updated_at = now_utc()
        self.db.flush()
        return profile

    def create_idea(self, user_id: UUID, data: IdeaInput) -> Idea:
        idea = Idea(user_id=user_id, title=data.title, source=data.source)
        self.db.add(idea)
        self.db.flush()
        self.db.add(IdeaVersion(idea_id=idea.id, version=1, text=data.text))
        self.db.flush()
        return idea

    def ideas(self, user_id: UUID, limit: int, offset: int) -> list[Idea]:
        return list(
            self.db.scalars(
                select(Idea)
                .where(Idea.user_id == user_id)
                .order_by(Idea.created_at.desc(), Idea.id)
                .limit(limit)
                .offset(offset)
            )
        )

    def owned_idea(self, user_id: UUID, idea_id: UUID, *, lock: bool = False) -> Idea | None:
        query = select(Idea).where(Idea.id == idea_id, Idea.user_id == user_id)
        return self.db.scalar(query.with_for_update() if lock else query)

    def versions(self, idea_id: UUID) -> list[IdeaVersion]:
        return list(
            self.db.scalars(
                select(IdeaVersion)
                .where(IdeaVersion.idea_id == idea_id)
                .order_by(IdeaVersion.version)
            )
        )

    def append_version(self, user_id: UUID, idea_id: UUID, text: str) -> IdeaVersion | None:
        if self.owned_idea(user_id, idea_id, lock=True) is None:
            return None
        latest = (
            self.db.scalar(
                select(func.max(IdeaVersion.version)).where(IdeaVersion.idea_id == idea_id)
            )
            or 0
        )
        version = IdeaVersion(idea_id=idea_id, version=latest + 1, text=text)
        self.db.add(version)
        self.db.flush()
        return version
