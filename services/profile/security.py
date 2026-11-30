"""Password hashing and revocable opaque sessions; no token/password logging."""

import hashlib
import re
import secrets
from threading import BoundedSemaphore
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import UUID

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from pydantic import ValidationError

from services.profile.cache import Store
from shared.contracts import ErrorCode, SessionRecord, SessionResponse


class ServiceError(Exception):
    def __init__(self, status: int, code: ErrorCode, message: str) -> None:
        self.status, self.code, self.message = status, code, message
        super().__init__(message)


def unauthenticated() -> ServiceError:
    return ServiceError(401, "authentication_required", "Authentication required")


def session_key(token: str) -> str:
    return "ig:session:" + hashlib.sha256(token.encode()).hexdigest()


def profile_key(user_id: UUID, version: int, rubric_version: str) -> str:
    return f"ig:profile:{user_id}:p{version}:r{rubric_version}"


class Passwords:
    def __init__(self) -> None:
        self.hasher = PasswordHasher(memory_cost=19456, time_cost=2, parallelism=1)
        self.slots = BoundedSemaphore(2)
        self.dummy_hash = self.hash(secrets.token_urlsafe(32))

    def hash(self, password: str) -> str:
        with self.slots:
            return self.hasher.hash(password)

    def verify(self, password_hash: str, password: str) -> bool:
        try:
            with self.slots:
                return self.hasher.verify(password_hash, password)
        except (VerificationError, ValueError):
            return False


class Sessions:
    def __init__(
        self, store: Store, ttl: int, clock: Callable[[], datetime] = lambda: datetime.now(UTC)
    ) -> None:
        self.store, self.ttl, self.clock = store, ttl, clock

    def create(self, user_id: UUID) -> SessionResponse:
        token = secrets.token_urlsafe(32)
        now = self.clock()
        record = SessionRecord(
            user_id=user_id, created_at=now, expires_at=now + timedelta(seconds=self.ttl)
        )
        self.store.set(session_key(token), record.model_dump_json(), self.ttl)
        return SessionResponse(access_token=token, expires_in=self.ttl)

    def resolve(self, token: str) -> UUID:
        if not re.fullmatch(r"[A-Za-z0-9_-]{43,128}", token):
            raise unauthenticated()
        key = session_key(token)
        raw = self.store.get(key)
        if raw is None:
            raise unauthenticated()
        try:
            record = SessionRecord.model_validate_json(raw)
        except ValidationError:
            self.store.delete(key)
            raise unauthenticated() from None
        if record.expires_at <= self.clock():
            self.store.delete(key)
            raise unauthenticated()
        return record.user_id

    def revoke(self, token: str) -> None:
        self.store.delete(session_key(token))
