"""Canonical M1/M2 v1 data contracts derived from Project_Guide.pdf section 2.

These models validate data, not authentication or authorization. Internal session
records must never be returned through the public API.
"""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    SecretStr,
    StringConstraints,
    field_validator,
    model_validator,
)

CONTRACT_VERSION = "m1-m2.v1.1"
Label = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Password = Annotated[SecretStr, Field(min_length=8, max_length=128)]
Goal = Literal["startup", "portfolio", "course_project"]
Compute = Literal["laptop", "free_gpu", "paid"]


class Contract(BaseModel):
    """Reject unknown fields so client mistakes cannot silently change meaning."""

    model_config = ConfigDict(extra="forbid")


class Credentials(Contract):
    email: EmailStr
    password: Password

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: object) -> object:
        # Application account identifiers are case-insensitive, including local part.
        return value.strip().casefold() if isinstance(value, str) else value


class RegistrationRequest(Credentials):
    """Registration input only. Password is never part of a user response."""

    @field_validator("password")
    @classmethod
    def require_special_character(cls, value: SecretStr) -> SecretStr:
        if not any(not char.isalnum() and not char.isspace() for char in value.get_secret_value()):
            raise ValueError("Include at least one special character, such as $, @, # or &")
        return value


class LoginRequest(Credentials):
    """Verify existing credentials without imposing new registration composition rules."""


class UserResponse(Contract):
    id: UUID
    email: EmailStr
    created_at: AwareDatetime


class SessionResponse(Contract):
    """A login result is intentionally credential-bearing; never log its body."""

    access_token: Annotated[str, Field(min_length=32, max_length=512, repr=False)]
    token_type: Literal["bearer"] = "bearer"
    expires_in: Annotated[int, Field(strict=True, gt=0)]


class StudentProfileInput(Contract):
    skills: Annotated[list[Label], Field(min_length=5, max_length=20)]
    hours_per_week: Annotated[float, Field(strict=True, ge=0, le=168, allow_inf_nan=False)]
    weeks_available: Annotated[int, Field(strict=True, ge=1, le=104)]
    team_size: Annotated[int, Field(strict=True, ge=1, le=100)]
    compute: Compute
    goal: Goal
    interests: Annotated[list[Label], Field(max_length=30)] = Field(default_factory=list)

    @field_validator("skills", "interests")
    @classmethod
    def unique_labels(cls, values: list[str]) -> list[str]:
        if len({value.casefold() for value in values}) != len(values):
            raise ValueError("Labels must be unique ignoring case")
        return values


class StudentProfileResponse(StudentProfileInput):
    # Read legacy profiles so their owners can sign in and update to the new bounds.
    skills: Annotated[list[Label], Field(max_length=50)]
    user_id: UUID
    profile_version: Annotated[int, Field(strict=True, ge=1)]
    updated_at: AwareDatetime


class IdeaInput(Contract):
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]
    source: Literal["own", "generated"] = "own"


class IdeaResponse(Contract):
    id: UUID
    user_id: UUID
    title: str
    source: Literal["own", "generated"]
    created_at: AwareDatetime


class IdeaVersionResponse(Contract):
    idea_id: UUID
    version: Annotated[int, Field(strict=True, ge=1)]
    text: str
    created_at: AwareDatetime


class IdeaVersionInput(Contract):
    """Additive input for M2's append-only idea-version route."""

    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=10000)]


class SessionRecord(Contract):
    """Internal Redis value. Tokens/passwords/hashes are intentionally absent."""

    user_id: UUID
    created_at: AwareDatetime
    expires_at: AwareDatetime

    @model_validator(mode="after")
    def expiry_after_creation(self) -> "SessionRecord":
        if self.expires_at <= self.created_at:
            raise ValueError("Session expiration must follow creation")
        return self


class CacheVersions(Contract):
    profile_version: Annotated[int, Field(strict=True, ge=1)]
    rubric_version: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9_.@-]{1,64}$")]


ErrorCode = Literal[
    "validation_error",
    "authentication_required",
    "invalid_credentials",
    "forbidden",
    "not_found",
    "conflict",
    "dependency_unavailable",
    "http_error",
    "internal_error",
    "request_too_large",
    "rate_limited",
]


class ErrorDetail(Contract):
    code: ErrorCode
    message: str


class ErrorResponse(Contract):
    error: ErrorDetail
    request_id: UUID
