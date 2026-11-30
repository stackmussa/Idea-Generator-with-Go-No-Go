from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from services.profile.security import Passwords, ServiceError, Sessions, profile_key, session_key
from tests.helpers import MemoryStore


def test_password_hashes_are_salted_and_verifiable() -> None:
    passwords = Passwords()
    first, second = passwords.hash("a long password"), passwords.hash("a long password")
    assert first != second and first.startswith("$argon2id$")
    assert passwords.verify(first, "a long password")
    assert not passwords.verify(first, "a wrong password")
    assert not passwords.verify("invalid hash", "a long password")


def test_sessions_store_only_token_hash_and_revoke_independently() -> None:
    store, user = MemoryStore(), uuid4()
    sessions = Sessions(store, 3600)
    first, second = sessions.create(user), sessions.create(user)
    assert first.access_token != second.access_token
    assert sessions.resolve(first.access_token) == user
    assert first.access_token not in repr(store.data)
    assert session_key(first.access_token) in store.data
    sessions.revoke(first.access_token)
    with pytest.raises(ServiceError):
        sessions.resolve(first.access_token)
    assert sessions.resolve(second.access_token) == user


def test_expiration_is_checked_even_if_redis_ttl_has_not_removed_record() -> None:
    store = MemoryStore()
    now = [datetime.now(UTC)]
    sessions = Sessions(store, 60, lambda: now[0])
    token = sessions.create(uuid4()).access_token
    now[0] += timedelta(seconds=61)
    with pytest.raises(ServiceError):
        sessions.resolve(token)
    assert session_key(token) not in store.data


def test_corrupt_and_unknown_sessions_fail_closed() -> None:
    store = MemoryStore()
    token = "a" * 43
    store.set(session_key(token), '{"user_id":"invalid"}', 60)
    for value in (token, "invalid token", "b" * 43):
        with pytest.raises(ServiceError):
            Sessions(store, 60).resolve(value)


def test_cache_keys_separate_user_profile_and_rubric() -> None:
    user = uuid4()
    keys = {
        profile_key(user, 1, "r1"),
        profile_key(user, 2, "r1"),
        profile_key(user, 1, "r2"),
        profile_key(uuid4(), 1, "r1"),
    }
    assert len(keys) == 4
