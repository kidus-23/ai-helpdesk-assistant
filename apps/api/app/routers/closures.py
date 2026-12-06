"""Closure generation, employee review, approval, and manual export."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import PlainTextResponse
from contracts import ClosureDraft, Principal
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..audit import emit
from ..auth import require_permission
from ..db import get_db
from services.investigation.closure import (
    approve_draft,
    export_text,
    generate_draft,
    get_draft,
    update_draft,
)

router = APIRouter(tags=["closure"])


class ClosureEdit(BaseModel):
    issue_identification_method: str | None = None
    problem_description: str | None = None
    solution_provided: str | None = None


def _correlation(request: Request) -> str:
    return getattr(request.state, "correlation_id", "unknown")


@router.post("/investigations/{investigation_id}/closure-draft", response_model=ClosureDraft)
def create_closure(
    investigation_id: int,
    request: Request,
    user: Principal = Depends(require_permission("closure:write")),
    db: Session = Depends(get_db),
) -> ClosureDraft:
    draft = generate_draft(db, user=user, investigation_id=investigation_id)
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="closure.generate",
        resource=f"investigation:{investigation_id}",
        decision="allowed",
        metadata={"draft_id": draft.id, "factuality": draft.factuality},
    )
    db.commit()
    return draft


@router.get("/closures/{investigation_id}", response_model=ClosureDraft)
def read_closure(
    investigation_id: int,
    user: Principal = Depends(require_permission("closure:write")),
    db: Session = Depends(get_db),
) -> ClosureDraft:
    return get_draft(db, user, investigation_id)


@router.patch("/closures/{investigation_id}", response_model=ClosureDraft)
def edit_closure(
    investigation_id: int,
    payload: ClosureEdit,
    request: Request,
    user: Principal = Depends(require_permission("closure:write")),
    db: Session = Depends(get_db),
) -> ClosureDraft:
    draft = update_draft(
        db,
        user=user,
        investigation_id=investigation_id,
        sections={
            key: value for key, value in payload.model_dump().items() if value is not None
        },
    )
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="closure.edit",
        resource=f"investigation:{investigation_id}",
        decision="allowed",
        metadata={"draft_id": draft.id},
    )
    db.commit()
    return draft


@router.post("/closures/{investigation_id}/approve", response_model=ClosureDraft)
def approve_closure(
    investigation_id: int,
    request: Request,
    user: Principal = Depends(require_permission("closure:approve")),
    db: Session = Depends(get_db),
) -> ClosureDraft:
    draft = approve_draft(db, user=user, investigation_id=investigation_id)
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="closure.approve",
        resource=f"investigation:{investigation_id}",
        decision="allowed",
        metadata={
            "draft_id": draft.id,
            "submission": draft.submission_result,
            "posted_as": user.subject,
        },
    )
    db.commit()
    return draft


@router.get("/closures/{investigation_id}/export", response_class=PlainTextResponse)
def export_closure(
    investigation_id: int,
    user: Principal = Depends(require_permission("closure:write")),
    db: Session = Depends(get_db),
) -> str:
    return export_text(get_draft(db, user, investigation_id))
