from collections.abc import Iterator
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from services.profile.app import create_app
from services.profile.config import Settings
from services.profile.security import profile_key, session_key
from tests.helpers import MemoryStore


@pytest.fixture
def store() -> MemoryStore:
    return MemoryStore()


@pytest.fixture
def client(engine: Engine, store: MemoryStore) -> Iterator[TestClient]:
    with TestClient(
        create_app(Settings(database_url="unused"), engine, store), raise_server_exceptions=False
    ) as c:
        yield c


def account(client: TestClient, email: str = "user@example.com") -> tuple[str, str]:
    data = {"email": email, "password": "a long password!"}
    registered = client.post("/auth/register", json=data)
    assert registered.status_code == 201, registered.text
    login = client.post("/auth/login", json=data)
    assert login.status_code == 200, login.text
    return registered.json()["id"], login.json()["access_token"]


def profile_payload() -> dict[str, object]:
    return {
        "skills": ["Python", "React", "SQL", "Git", "Problem solving"],
        "hours_per_week": 10,
        "weeks_available": 12,
        "team_size": 2,
        "compute": "laptop",
        "goal": "course_project",
    }


def test_registration_login_and_logout(client: TestClient, store: MemoryStore) -> None:
    user_id, token = account(client)
    assert (
        client.post(
            "/auth/register", json={"email": "USER@example.com", "password": "another password!"}
        ).status_code
        == 409
    )
    headers = {"Authorization": f"Bearer {token}"}
    assert client.get("/profile", headers=headers).status_code == 404
    assert client.post("/auth/logout", headers=headers).status_code == 204
    assert store.get(session_key(token)) is None
    assert client.get("/profile", headers=headers).status_code == 401
    assert (
        user_id
        not in client.post(
            "/auth/login", json={"email": "unknown@example.com", "password": "a long password!"}
        ).text
    )


def test_wrong_password_and_unknown_account_have_same_error(client: TestClient) -> None:
    account(client)
    results = [
        client.post("/auth/login", json={"email": email, "password": "wrong long password"})
        for email in ("user@example.com", "missing@example.com")
    ]
    assert [r.status_code for r in results] == [401, 401]
    assert results[0].json()["error"] == results[1].json()["error"]
    assert results[0].headers["WWW-Authenticate"] == "Bearer"


def test_profile_version_cache_and_user_isolation(client: TestClient, store: MemoryStore) -> None:
    user_id, token = account(client)
    headers = {"Authorization": f"Bearer {token}"}
    first = client.put("/profile", json=profile_payload(), headers=headers)
    assert first.status_code == 200 and first.json()["profile_version"] == 1
    cached = client.get("/profile", headers=headers)
    assert cached.headers["X-Cache"] == "HIT"
    changed = profile_payload() | {"hours_per_week": 20}
    second = client.put("/profile", json=changed, headers=headers)
    assert second.json()["profile_version"] == 2
    assert client.get("/profile", headers=headers).json()["hours_per_week"] == 20
    _, other = account(client, "other@example.com")
    assert client.get("/profile", headers={"Authorization": f"Bearer {other}"}).status_code == 404
    assert ":p2:rv1" in next(k for k in store.data if user_id in k and ":p2:" in k)


def test_profile_validation_and_missing_auth(client: TestClient) -> None:
    assert client.get("/profile").status_code == 401
    assert client.get("/profile", headers={"Authorization": "Bearer invalid"}).status_code == 401
    _, token = account(client)
    payload = profile_payload() | {"user_id": str(uuid4())}
    response = client.put("/profile", json=payload, headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 422 and "user_id" not in response.text


def test_cache_does_not_accept_wrong_user_payload(client: TestClient, store: MemoryStore) -> None:
    from uuid import UUID

    user_id, token = account(client)
    headers = {"Authorization": f"Bearer {token}"}
    saved = client.put("/profile", json=profile_payload(), headers=headers).json()
    saved["user_id"] = str(uuid4())
    import json

    store.set(profile_key(UUID(user_id), 1, "v1"), json.dumps(saved), 60)
    result = client.get("/profile", headers=headers)
    assert result.json()["user_id"] == user_id
    assert result.headers["X-Cache"] == "MISS"


def test_dependency_readiness_and_session_fail_closed(
    client: TestClient, store: MemoryStore
) -> None:
    _, token = account(client)
    assert client.get("/ready").status_code == 200
    store.unavailable = True
    assert client.get("/health").status_code == 200
    for path in ("/ready", "/profile"):
        response = client.get(path, headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 503 and "private" not in response.text


def test_auth_rate_limit(client: TestClient, store: MemoryStore) -> None:
    for _ in range(10):
        assert (
            client.post(
                "/auth/login", json={"email": "absent@example.com", "password": "a long password!"}
            ).status_code
            == 401
        )
    assert (
        client.post(
            "/auth/login", json={"email": "absent@example.com", "password": "a long password!"}
        ).status_code
        == 429
    )
    store.now += 61
    assert (
        client.post(
            "/auth/login", json={"email": "absent@example.com", "password": "a long password!"}
        ).status_code
        == 401
    )


def test_idea_history_and_cross_user_access(client: TestClient) -> None:
    _, token = account(client)
    headers = {"Authorization": f"Bearer {token}"}
    created = client.post(
        "/ideas", json={"title": "Study helper", "text": "First"}, headers=headers
    )
    assert created.status_code == 201
    idea_id = created.json()["id"]
    path = f"/ideas/{idea_id}/versions"
    assert client.post(path, json={"text": "Second"}, headers=headers).json()["version"] == 2
    assert [v["text"] for v in client.get(path, headers=headers).json()] == ["First", "Second"]
    _, other = account(client, "other@example.com")
    other_headers = {"Authorization": f"Bearer {other}"}
    assert client.get("/ideas", headers=other_headers).json() == []
    assert client.get(path, headers=other_headers).status_code == 404
    assert client.post(path, json={"text": "Third"}, headers=other_headers).status_code == 404
    assert (
        client.post(
            "/ideas", json={"title": "Fake", "text": "Fake", "source": "generated"}, headers=headers
        ).status_code
        == 403
    )
