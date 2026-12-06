"""M2 persistence boundary for M3; internal writes require a dedicated service secret."""

import hmac
import hashlib
import os
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from services.profile.models import Evaluation, User, WorkflowRun, now_utc
from services.profile.repository import Repository
from services.profile.routes import current_user, database
from shared.decision import EvaluatedIdea, PersistEvaluation, ProductRun

router = APIRouter()


def workflow_service(request: Request) -> None:
    expected = os.getenv("WORKFLOW_SERVICE_TOKEN", "")
    if not expected:
        raise HTTPException(503)
    if not hmac.compare_digest(expected, request.headers.get("X-Workflow-Token", "")):
        raise HTTPException(403)


@router.put("/internal/workflows/{run_id}", dependencies=[Depends(workflow_service)])
def save_run(
    run_id: UUID, body: ProductRun, db: Annotated[Session, Depends(database)]
) -> dict[str, str]:
    if run_id != body.run_id:
        raise HTTPException(422)
    row = db.scalar(select(WorkflowRun).where(WorkflowRun.id == run_id).with_for_update())
    if row is None:
        if body.revision != 1:
            raise HTTPException(409)
        if Repository(db).user(body.user_id) is None:
            raise HTTPException(404)
        row = WorkflowRun(id=run_id, user_id=body.user_id, payload=body.model_dump(mode="json"))
        db.add(row)
    else:
        old = ProductRun.model_validate(row.payload)
        if (
            row.user_id != body.user_id
            or old.kind != body.kind
            or body.revision != old.revision + 1
            or len(body.events) < len(old.events)
            or body.events[: len(old.events)] != old.events
        ):
            raise HTTPException(409)
        if old.status in {"completed", "failed", "cancelled"} and old != body:
            # Completed evaluations stay immutable. M12 may append one owned
            # challenge record without altering the stored decision or run.
            append = (
                old.status == "completed"
                and len(body.challenges) == len(old.challenges) + 1
                and body.challenges[:-1] == old.challenges
                and body.model_copy(update={"challenges": old.challenges,
                                            "revision": old.revision}) == old
            )
            if not append:
                raise HTTPException(409)
        row.payload = body.model_dump(mode="json")
        row.updated_at = now_utc()
    db.commit()
    return {"status": "saved"}


@router.get(
    "/internal/workflows/{run_id}",
    response_model=ProductRun,
    dependencies=[Depends(workflow_service)],
)
def load_run(run_id: UUID, user_id: UUID, db: Annotated[Session, Depends(database)]) -> ProductRun:
    row = db.scalar(
        select(WorkflowRun).where(WorkflowRun.id == run_id, WorkflowRun.user_id == user_id)
    )
    if row is None:
        raise HTTPException(404)
    return ProductRun.model_validate(row.payload)


@router.post(
    "/internal/evaluations", response_model=EvaluatedIdea, dependencies=[Depends(workflow_service)]
)
def save_evaluation(
    body: PersistEvaluation, db: Annotated[Session, Depends(database)]
) -> EvaluatedIdea:
    run = db.scalar(
        select(WorkflowRun)
        .where(WorkflowRun.id == body.run_id, WorkflowRun.user_id == body.user_id)
        .with_for_update()
    )
    if run is None or body.snapshot.profile.user_id != body.user_id:
        raise HTTPException(404)
    stored_run = ProductRun.model_validate(run.payload)
    if stored_run.status != "persisting":
        raise HTTPException(409)
    if body.idea.model_dump() != body.snapshot.idea.model_dump():
        raise HTTPException(422)
    request_key = hashlib.sha256(
        (str(body.run_id) + str(body.idea_id) + body.idea.title + body.idea.text).encode()
    ).hexdigest()
    existing = db.scalar(select(Evaluation).where(Evaluation.request_key == request_key))
    if existing:
        return EvaluatedIdea.model_validate(existing.payload)
    repo = Repository(db)
    if body.idea_id is None:
        idea = repo.create_idea(body.user_id, body.idea)
        version = 1
    else:
        owned = repo.owned_idea(body.user_id, body.idea_id, lock=True)
        if owned is None:
            raise HTTPException(404)
        idea = owned
        versions = repo.versions(idea.id)
        latest = versions[-1]
        if body.baseline_version is not None and latest.version != body.baseline_version:
            raise HTTPException(409)
        if body.append_version or latest.text != body.idea.text:
            appended = repo.append_version(body.user_id, idea.id, body.idea.text)
            assert appended is not None
            version = appended.version
        else:
            version = latest.version
    result = EvaluatedIdea(
        idea_id=idea.id,
        version=version,
        run_id=body.run_id,
        title=idea.title,
        text=body.idea.text,
        snapshot=body.snapshot,
        decision=body.decision,
    )
    db.add(
        Evaluation(
            request_key=request_key,
            run_id=body.run_id,
            user_id=body.user_id,
            idea_id=idea.id,
            version=version,
            payload=result.model_dump(mode="json"),
        )
    )
    db.commit()
    return result


@router.get("/ideas/{idea_id}/evaluations", response_model=list[EvaluatedIdea])
def evaluations(
    idea_id: UUID,
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(database)],
) -> list[EvaluatedIdea]:
    if Repository(db).owned_idea(user.id, idea_id) is None:
        raise HTTPException(404)
    rows = db.scalars(
        select(Evaluation)
        .where(Evaluation.idea_id == idea_id, Evaluation.user_id == user.id)
        .order_by(Evaluation.created_at, Evaluation.id)
    )
    return [EvaluatedIdea.model_validate(row.payload) for row in rows]


@router.get("/evaluations", response_model=list[EvaluatedIdea])
def history(
    user: Annotated[User, Depends(current_user)],
    db: Annotated[Session, Depends(database)],
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[EvaluatedIdea]:
    rows = db.scalars(
        select(Evaluation)
        .where(Evaluation.user_id == user.id)
        .order_by(Evaluation.created_at.desc(), Evaluation.id)
        .limit(limit)
    )
    return [EvaluatedIdea.model_validate(row.payload) for row in rows]
