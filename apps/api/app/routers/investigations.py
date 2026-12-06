"""Investigation lifecycle endpoints."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends, Request
from contracts import Investigation as InvestigationContract, Principal
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..audit import emit
from ..auth import require_permission
from ..config import get_settings
from ..db import get_db
from ..db import as_utc
from ..errors import AppError
from ..models import ActionApproval, Investigation, User
from services.investigation.ask import ask as ask_question
from services.investigation.orchestrator import (
    decide_approval,
    investigation_contract,
    record_step,
    start_investigation,
)

router = APIRouter(prefix="/investigations", tags=["investigation"])
actions_router = APIRouter(prefix="/actions", tags=["approval"])


class StartRequest(BaseModel):
    ticket_id: int
    symptoms: str = Field(min_length=3, max_length=1000)
    environment: str = ""


class StepRequest(BaseModel):
    hypothesis: str = ""
    planned_action: str = Field(min_length=3, max_length=500)
    risk_class: Literal["read_only", "modifying"] = "read_only"
    status: Literal["executed", "failed", "skipped"] = "executed"
    outcome: str = ""
    evidence_ids: list[str] = Field(default_factory=list)
    parameters: dict = Field(default_factory=dict)
    new_rationale: str | None = None
    confirm_success: bool = False


class ApprovalRequest(BaseModel):
    decision: Literal["approved", "denied"]


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


def _correlation(request: Request) -> str:
    return getattr(request.state, "correlation_id", "unknown")


def _owned(db: Session, user: Principal, investigation_id: int) -> Investigation:
    investigation = (
        db.query(Investigation).filter(Investigation.id == investigation_id).first()
    )
    if investigation is None:
        raise AppError("INVESTIGATION_NOT_FOUND", "No investigation has that id.", 404)
    owner = db.query(User).filter(User.id == investigation.user_id).first()
    if owner is None or (owner.subject != user.subject and "admin" not in user.roles):
        raise AppError(
            "INVESTIGATION_FORBIDDEN",
            "This investigation belongs to another employee.",
            404,
        )
    return investigation


@router.post("", response_model=InvestigationContract)
def create_investigation(
    payload: StartRequest,
    request: Request,
    user: Principal = Depends(require_permission("investigation:write")),
    db: Session = Depends(get_db),
) -> InvestigationContract:
    result = start_investigation(
        db,
        user=user,
        ticket_id=payload.ticket_id,
        symptoms=payload.symptoms,
        environment=payload.environment,
    )
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="investigation.start",
        resource=f"investigation:{result.id}",
        decision="allowed",
        metadata={"ticket_id": result.ticket_id, "state": result.state},
    )
    db.commit()
    return result


@router.get("", response_model=list[InvestigationContract])
def list_investigations(
    user: Principal = Depends(require_permission("investigation:write")),
    db: Session = Depends(get_db),
) -> list[InvestigationContract]:
    user_row = db.query(User).filter(User.subject == user.subject).first()
    if user_row is None:
        return []
    rows = (
        db.query(Investigation)
        .filter(Investigation.user_id == user_row.id)
        .order_by(Investigation.updated_at.desc())
        .all()
    )
    return [investigation_contract(db, row) for row in rows]


@router.get("/{investigation_id}", response_model=InvestigationContract)
def get_investigation(
    investigation_id: int,
    user: Principal = Depends(require_permission("investigation:write")),
    db: Session = Depends(get_db),
) -> InvestigationContract:
    investigation = _owned(db, user, investigation_id)
    return investigation_contract(db, investigation)


@router.get("/{investigation_id}/approvals")
def list_approvals(
    investigation_id: int,
    user: Principal = Depends(require_permission("investigation:write")),
    db: Session = Depends(get_db),
) -> list[dict]:
    _owned(db, user, investigation_id)
    rows = (
        db.query(ActionApproval)
        .filter(ActionApproval.investigation_id == investigation_id)
        .order_by(ActionApproval.id)
        .all()
    )
    return [
        {
            "id": str(row.id),
            "decision": row.decision,
            "risk_class": row.risk_class,
            "action_intent": row.action_intent,
            "approver": row.approver,
            "expires_at": as_utc(row.expires_at).isoformat() if row.expires_at else None,
        }
        for row in rows
    ]


@router.post("/{investigation_id}/steps", response_model=InvestigationContract)
def add_step(
    investigation_id: int,
    payload: StepRequest,
    request: Request,
    user: Principal = Depends(require_permission("investigation:write")),
    db: Session = Depends(get_db),
) -> InvestigationContract:
    result = record_step(
        db, user=user, investigation_id=investigation_id, payload=payload.model_dump()
    )
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="investigation.step",
        resource=f"investigation:{investigation_id}",
        decision="allowed" if payload.risk_class == "read_only" else "pending_approval",
        metadata={"risk_class": payload.risk_class, "state": result.state},
    )
    db.commit()
    return result


@router.post("/{investigation_id}/ask")
def ask(
    investigation_id: int,
    payload: AskRequest,
    request: Request,
    user: Principal = Depends(require_permission("investigation:write")),
    db: Session = Depends(get_db),
) -> dict:
    result = ask_question(
        db,
        user=user,
        investigation_id=investigation_id,
        question=payload.question,
        settings=get_settings(),
    )
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="investigation.ask",
        resource=f"investigation:{investigation_id}",
        decision="blocked" if result["blocked"] else "allowed",
        metadata={"code": result["code"], "question_length": len(payload.question)},
    )
    db.commit()
    return result


@actions_router.post("/{approval_id}/approval", response_model=InvestigationContract)
def approve_action(
    approval_id: int,
    payload: ApprovalRequest,
    request: Request,
    user: Principal = Depends(require_permission("investigation:write")),
    db: Session = Depends(get_db),
) -> InvestigationContract:
    result = decide_approval(
        db, user=user, approval_id=approval_id, decision=payload.decision
    )
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="action.approval",
        resource=f"action:{approval_id}",
        decision=payload.decision,
        metadata={
            "investigation_id": result.id,
            "state": result.state,
            "reason": (
                "explicitly denied by the employee"
                if payload.decision == "denied"
                else "explicitly approved by the employee"
            ),
        },
    )
    db.commit()
    return result
