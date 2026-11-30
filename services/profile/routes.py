"""HTTP validation/auth boundary; database access stays in repository/service."""

from collections.abc import Iterator
from dataclasses import dataclass
from typing import Annotated, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session, sessionmaker

from services.profile.cache import Store
from services.profile.config import Settings
from services.profile.models import User
from services.profile.repository import Repository
from services.profile.security import Passwords, ServiceError, Sessions, unauthenticated
from services.profile.service import Service, public_idea, public_version
from shared.contracts import (
    IdeaInput,
    IdeaResponse,
    IdeaVersionInput,
    IdeaVersionResponse,
    LoginRequest,
    RegistrationRequest,
    SessionResponse,
    StudentProfileInput,
    StudentProfileResponse,
    UserResponse,
)


@dataclass
class Resources:
    settings: Settings
    factory: sessionmaker[Session]
    store: Store
    passwords: Passwords
    sessions: Sessions
    revision: str


def resources(request: Request) -> Resources:
    return cast(Resources, request.app.state.resources)


def database(request: Request) -> Iterator[Session]:
    with resources(request).factory() as db:
        yield db


bearer = HTTPBearer(auto_error=False)


def current_user(
    request: Request,
    db: Annotated[Session, Depends(database)],
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    if credentials is None:
        raise unauthenticated()
    user_id = resources(request).sessions.resolve(credentials.credentials)
    user = Repository(db).user(user_id)
    if user is None:
        raise unauthenticated()
    return user


def service(request: Request, db: Annotated[Session, Depends(database)]) -> Service:
    r = resources(request)
    return Service(Repository(db), r.store, r.settings)


router = APIRouter()


@router.post("/auth/register", response_model=UserResponse, status_code=201)
def register(
    data: RegistrationRequest, request: Request, app: Annotated[Service, Depends(service)]
) -> UserResponse:
    return app.register(data, resources(request).passwords)


@router.post("/auth/login", response_model=SessionResponse)
def login(
    data: LoginRequest, request: Request, app: Annotated[Service, Depends(service)]
) -> SessionResponse:
    r = resources(request)
    return app.login(data, r.passwords, r.sessions)


@router.post("/auth/logout", status_code=204)
def logout(
    request: Request,
    user: Annotated[User, Depends(current_user)],
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)],
) -> Response:
    resources(request).sessions.revoke(credentials.credentials)
    return Response(status_code=204)


@router.get("/profile", response_model=StudentProfileResponse)
def get_profile(
    response: Response,
    user: Annotated[User, Depends(current_user)],
    app: Annotated[Service, Depends(service)],
) -> StudentProfileResponse:
    result, hit = app.profile(user)
    response.headers["X-Cache"] = "HIT" if hit else "MISS"
    return result


@router.put("/profile", response_model=StudentProfileResponse)
def put_profile(
    data: StudentProfileInput,
    user: Annotated[User, Depends(current_user)],
    app: Annotated[Service, Depends(service)],
) -> StudentProfileResponse:
    return app.put_profile(user, data)


@router.post("/ideas", response_model=IdeaResponse, status_code=201)
def create_idea(
    data: IdeaInput,
    user: Annotated[User, Depends(current_user)],
    app: Annotated[Service, Depends(service)],
) -> IdeaResponse:
    return app.create_idea(user, data)


@router.get("/ideas", response_model=list[IdeaResponse])
def list_ideas(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(database)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[IdeaResponse]:
    return [public_idea(idea) for idea in Repository(db).ideas(user.id, limit, offset)]


@router.get("/ideas/{idea_id}/versions", response_model=list[IdeaVersionResponse])
def list_versions(
    idea_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(database)],
) -> list[IdeaVersionResponse]:
    repo = Repository(db)
    if repo.owned_idea(user.id, idea_id) is None:
        raise ServiceError(404, "not_found", "Idea not found")
    return [public_version(version) for version in repo.versions(idea_id)]


@router.post("/ideas/{idea_id}/versions", response_model=IdeaVersionResponse, status_code=201)
def append_version(
    idea_id: UUID,
    data: IdeaVersionInput,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(database)],
) -> IdeaVersionResponse:
    version = Repository(db).append_version(user.id, idea_id, data.text)
    if version is None:
        raise ServiceError(404, "not_found", "Idea not found")
    db.commit()
    return public_version(version)
