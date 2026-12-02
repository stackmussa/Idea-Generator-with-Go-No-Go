"""Contract examples and security-sensitive validation boundaries."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from pydantic import ValidationError

from shared.contracts import (
    CacheVersions,
    IdeaInput,
    LoginRequest,
    RegistrationRequest,
    SessionRecord,
    SessionResponse,
    StudentProfileInput,
    StudentProfileResponse,
    UserResponse,
)


def profile_payload() -> dict[str, object]:
    return {
        "skills": ["Python", "React", "SQL", "Git", "Problem solving"],
        "hours_per_week": 10,
        "weeks_available": 12,
        "team_size": 2,
        "compute": "laptop",
        "goal": "course_project",
        "interests": ["education"],
    }


def test_official_profile_roundtrip_and_zero_hours() -> None:
    data = profile_payload()
    data["hours_per_week"] = 0
    profile = StudentProfileInput.model_validate(data)
    assert StudentProfileInput.model_validate_json(profile.model_dump_json()) == profile
    response = StudentProfileResponse(
        **profile.model_dump(), user_id=uuid4(), profile_version=1, updated_at=datetime.now(UTC)
    )
    assert response.profile_version == 1


@pytest.mark.parametrize(
    "field,value",
    [
        ("hours_per_week", -1),
        ("hours_per_week", 169),
        ("hours_per_week", "10"),
        ("hours_per_week", True),
        ("hours_per_week", float("nan")),
        ("hours_per_week", float("inf")),
        ("weeks_available", 0),
        ("weeks_available", 105),
        ("weeks_available", True),
        ("team_size", 0),
        ("team_size", "2"),
        ("compute", "supercomputer"),
        ("goal", "unknown"),
        ("skills", ["   "]),
        ("skills", ["Python", "python"]),
        ("interests", ["AI", "ai"]),
        ("user_id", str(uuid4())),
        ("profile_version", 99),
    ],
)
def test_profile_rejects_invalid_or_server_owned_fields(field: str, value: object) -> None:
    payload = profile_payload()
    payload[field] = value
    with pytest.raises(ValidationError):
        StudentProfileInput.model_validate(payload)


def test_profile_trims_labels_and_reads_legacy_profiles() -> None:
    payload = profile_payload()
    payload["skills"] = [" Python ", "React", "SQL", "Git", "Research"]
    payload["interests"] = [" education "]
    assert StudentProfileInput.model_validate(payload).interests == ["education"]
    with pytest.raises(ValidationError):
        StudentProfileInput.model_validate(payload | {"skills": []})
    legacy = StudentProfileResponse.model_validate(
        payload
        | {"skills": [], "user_id": uuid4(), "profile_version": 1, "updated_at": datetime.now(UTC)}
    )
    assert legacy.skills == []


@pytest.mark.parametrize(
    "count,valid", [(0, False), (4, False), (5, True), (20, True), (21, False)]
)
def test_profile_skill_selection_bounds(count: int, valid: bool) -> None:
    payload = profile_payload() | {"skills": [f"Custom skill {i}" for i in range(count)]}
    if valid:
        assert len(StudentProfileInput.model_validate(payload).skills) == count
    else:
        with pytest.raises(ValidationError):
            StudentProfileInput.model_validate(payload)


@pytest.mark.parametrize("password", ["1234567$", "abcdefg@", "welcome#", "custom &"])
def test_eight_character_registration_password_with_special(password: str) -> None:
    assert (
        RegistrationRequest(email="u@example.com", password=password).password.get_secret_value()
        == password
    )


@pytest.mark.parametrize("password", ["short!", "abcdefgh", "abcdefg ", "a" * 129 + "!"])
def test_registration_rejects_missing_symbol_or_invalid_length(password: str) -> None:
    with pytest.raises(ValidationError):
        RegistrationRequest(email="u@example.com", password=password)


def test_legacy_login_does_not_require_new_registration_composition() -> None:
    assert (
        LoginRequest(email="u@example.com", password="old password").password.get_secret_value()
        == "old password"
    )


def test_credentials_normalize_email_without_changing_password() -> None:
    password = "  a long password!  "
    for schema in (RegistrationRequest, LoginRequest):
        value = schema(email="  Student@Example.COM ", password=password)
        assert value.email == "student@example.com"
        assert value.password.get_secret_value() == password
        assert password not in repr(value)
        assert password not in value.model_dump_json()


@pytest.mark.parametrize(
    "email,password",
    [
        ("not-an-email", "a long password!"),
        ("student@example.com", "short"),
        ("student@example.com", "a" * 129),
    ],
)
def test_credentials_reject_invalid_values(email: str, password: str) -> None:
    with pytest.raises(ValidationError):
        RegistrationRequest(email=email, password=password)


def test_user_response_cannot_contain_password_hash() -> None:
    with pytest.raises(ValidationError):
        UserResponse.model_validate(
            {
                "id": str(uuid4()),
                "email": "u@example.com",
                "created_at": datetime.now(UTC),
                "password_hash": "hash",
            }
        )


def test_session_record_is_internal_bounded_and_timezone_aware() -> None:
    now = datetime.now(UTC)
    record = SessionRecord(user_id=uuid4(), created_at=now, expires_at=now + timedelta(hours=1))
    assert set(record.model_dump()) == {"user_id", "created_at", "expires_at"}
    with pytest.raises(ValidationError):
        SessionRecord(user_id=uuid4(), created_at=now, expires_at=now)
    with pytest.raises(ValidationError):
        SessionRecord(user_id=uuid4(), created_at=now.replace(tzinfo=None), expires_at=now)
    token = SessionResponse(access_token="t" * 43, expires_in=3600)
    assert "t" * 43 not in repr(token)
    assert token.model_dump()["access_token"] == "t" * 43


def test_cache_versions_require_both_versions() -> None:
    with pytest.raises(ValidationError):
        CacheVersions.model_validate({"profile_version": 1})
    assert CacheVersions(profile_version=2, rubric_version="demand_pain@v3").profile_version == 2


def test_idea_input_rejects_blank_text_and_unknown_source() -> None:
    assert IdeaInput(title=" Idea ", text=" Details ").title == "Idea"
    for data in (
        {"title": "Idea", "text": " "},
        {"title": "Idea", "text": "Details", "source": "scraped"},
    ):
        with pytest.raises(ValidationError):
            IdeaInput.model_validate(data)
