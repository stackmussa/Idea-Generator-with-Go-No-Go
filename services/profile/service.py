"""M2 business operations; repository queries remain HTTP-independent."""

import hashlib
from datetime import UTC, datetime

from pydantic import ValidationError
from redis.exceptions import RedisError
from sqlalchemy.exc import IntegrityError

from services.profile.cache import Store
from services.profile.config import Settings
from services.profile.models import Idea, IdeaVersion, Profile, User
from services.profile.repository import Repository
from services.profile.security import Passwords, ServiceError, Sessions, profile_key
from shared.contracts import (
    IdeaInput,
    IdeaResponse,
    IdeaVersionResponse,
    LoginRequest,
    RegistrationRequest,
    SessionResponse,
    StudentProfileInput,
    StudentProfileResponse,
    UserResponse,
)


def utc(value: datetime) -> datetime:
    # SQLite test storage loses offsets; all writes originate as UTC.
    return value.replace(tzinfo=UTC) if value.tzinfo is None else value.astimezone(UTC)


def public_user(user: User) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, created_at=utc(user.created_at))


def public_profile(profile: Profile) -> StudentProfileResponse:
    return StudentProfileResponse.model_validate(
        {
            "user_id": profile.user_id,
            "skills": profile.skills,
            "hours_per_week": profile.hours_per_week,
            "weeks_available": profile.weeks_available,
            "team_size": profile.team_size,
            "compute": profile.compute,
            "goal": profile.goal,
            "interests": profile.interests,
            "profile_version": profile.version,
            "updated_at": utc(profile.updated_at),
        }
    )


def public_idea(idea: Idea) -> IdeaResponse:
    return IdeaResponse.model_validate(
        {
            "id": idea.id,
            "user_id": idea.user_id,
            "title": idea.title,
            "source": idea.source,
            "created_at": utc(idea.created_at),
        }
    )


def public_version(version: IdeaVersion) -> IdeaVersionResponse:
    return IdeaVersionResponse(
        idea_id=version.idea_id,
        version=version.version,
        text=version.text,
        created_at=utc(version.created_at),
    )


class Service:
    def __init__(self, repo: Repository, store: Store, settings: Settings) -> None:
        self.repo, self.store, self.settings = repo, store, settings

    def rate_limit(self, scope: str, email: str) -> None:
        digest = hashlib.sha256(email.encode()).hexdigest()
        if not self.store.allow(f"ig:rate:{scope}:{digest}", self.settings.auth_attempts, 60):
            raise ServiceError(429, "rate_limited", "Too many authentication attempts")

    def register(self, data: RegistrationRequest, passwords: Passwords) -> UserResponse:
        self.rate_limit("register", str(data.email))
        try:
            user = self.repo.create_user(
                str(data.email), passwords.hash(data.password.get_secret_value())
            )
            self.repo.db.commit()
        except IntegrityError:
            self.repo.db.rollback()
            raise ServiceError(
                409, "conflict", "An account with this email already exists"
            ) from None
        return public_user(user)

    def login(
        self, data: LoginRequest, passwords: Passwords, sessions: Sessions
    ) -> SessionResponse:
        self.rate_limit("login", str(data.email))
        user = self.repo.user_by_email(str(data.email))
        valid = passwords.verify(
            user.password_hash if user else passwords.dummy_hash, data.password.get_secret_value()
        )
        if user is None or not valid:
            raise ServiceError(401, "invalid_credentials", "Invalid email or password")
        return sessions.create(user.id)

    def profile(self, user: User) -> tuple[StudentProfileResponse, bool]:
        version = self.repo.profile_version(user.id)
        if version is None:
            raise ServiceError(404, "not_found", "Profile not found")
        key = profile_key(user.id, version, self.settings.rubric_version)
        try:
            raw = self.store.get(key)
        except RedisError:
            raw = None  # Authentication was already checked; this is optional data caching.
        if raw:
            try:
                cached = StudentProfileResponse.model_validate_json(raw)
                if cached.user_id == user.id and cached.profile_version == version:
                    return cached, True
            except ValidationError:
                pass
        stored = self.repo.profile(user.id)
        if stored is None:
            raise ServiceError(404, "not_found", "Profile not found")
        result = public_profile(stored)
        self.cache_profile(result)
        return result, False

    def cache_profile(self, profile: StudentProfileResponse) -> None:
        try:
            self.store.set(
                profile_key(profile.user_id, profile.profile_version, self.settings.rubric_version),
                profile.model_dump_json(),
                self.settings.cache_ttl,
            )
        except RedisError:
            pass  # Do not report a committed database write as failed for optional caching.

    def put_profile(self, user: User, data: StudentProfileInput) -> StudentProfileResponse:
        profile = self.repo.put_profile(user.id, data)
        self.repo.db.commit()
        result = public_profile(profile)
        self.cache_profile(result)
        return result

    def create_idea(self, user: User, data: IdeaInput) -> IdeaResponse:
        if data.source != "own":
            raise ServiceError(
                403, "forbidden", "Generated ideas require trusted workflow integration"
            )
        idea = self.repo.create_idea(user.id, data)
        self.repo.db.commit()
        return public_idea(idea)
