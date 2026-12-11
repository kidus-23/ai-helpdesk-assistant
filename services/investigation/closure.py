"""Exact three-part closure drafts with review, approval, and manual export."""

from __future__ import annotations

import re

from sqlalchemy.orm import Session

from apps.api.app.config import get_settings
from apps.api.app.db import as_utc, utcnow
from apps.api.app.errors import AppError
from apps.api.app.models import ClosureDraft as ClosureDraftRow
from apps.api.app.models import (
    Investigation,
    InvestigationStep,
    Suggestion,
    SuggestionEvidence,
    User,
)
from contracts import ClosureDraft, Principal
from services.connectors.base import ActionApprovalContext, ApprovedClosure
from services.connectors.registry import close_connector, get_connector
from services.security.crypto import decrypt_field, encrypt_field

from .state import transition

HEADINGS = (
    "Issue Identification Method",
    "Problem Description",
    "Solution Provided",
)

_ABSOLUTE_CLAIMS = re.compile(r"\b(always|never|guaranteed|100%|every time)\b", re.I)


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


def _contract(row: ClosureDraftRow) -> ClosureDraft:
    return ClosureDraft(
        id=str(row.id),
        investigation_id=str(row.investigation_id),
        issue_identification_method=decrypt_field(row.issue_identification_method) or "",
        problem_description=decrypt_field(row.problem_description) or "",
        solution_provided=decrypt_field(row.solution_provided) or "",
        evidence_refs=list(row.evidence_refs or []),
        factuality=dict(row.factuality or {}),
        review_state=row.review_state,
        submission_result=row.submission_result,
    )


def _factuality(
    issue: str, problem: str, solution: str, evidence_refs: list[str]
) -> dict:
    unsupported: list[str] = []
    for name, text in zip(HEADINGS, (issue, problem, solution)):
        if not text.strip():
            unsupported.append(f"{name} is empty")
        elif _ABSOLUTE_CLAIMS.search(text):
            unsupported.append(f"{name} contains an unsupported absolute claim")
    return {
        "sections_present": all((issue, problem, solution)),
        "evidence_count": len(evidence_refs),
        "unsupported_claims": unsupported,
        "checked_at": utcnow().isoformat(),
    }


def generate_draft(
    db: Session, *, user: Principal, investigation_id: int
) -> ClosureDraft:
    investigation = _owned(db, user, investigation_id)
    existing = (
        db.query(ClosureDraftRow)
        .filter(ClosureDraftRow.investigation_id == investigation_id)
        .first()
    )
    if existing is not None:
        return _contract(existing)

    if investigation.state != "SuccessConfirmed":
        raise AppError(
            code="CLOSURE_BLOCKED",
            message="Closure can only be generated after successful resolution is confirmed.",
            status_code=409,
        )

    suggestion_ids = [
        row[0]
        for row in db.query(Suggestion.id)
        .filter(Suggestion.investigation_id == investigation_id)
        .all()
    ]
    evidence_rows = (
        db.query(SuggestionEvidence)
        .filter(SuggestionEvidence.suggestion_id.in_(suggestion_ids))
        .all()
        if suggestion_ids
        else []
    )
    refs = [str(row.id) for row in evidence_rows]
    titles = [(decrypt_field(row.excerpt) or "")[:120] for row in evidence_rows[:3]]

    issue = (
        "Identified from the investigation evidence: "
        + ("; ".join(titles) if titles else "the reported symptoms and recorded diagnostics")
    )
    problem = f"{investigation.symptoms or 'Reported symptoms'}"
    if investigation.environment:
        problem += f" Environment: {investigation.environment}."

    steps = (
        db.query(InvestigationStep)
        .filter(InvestigationStep.investigation_id == investigation_id)
        .order_by(InvestigationStep.seq)
        .all()
    )
    executed = [
        decrypt_field(step.outcome) or ""
        for step in steps
        if step.status == "executed" and step.outcome
    ]
    solution = (
        "Verified steps: " + "; ".join(executed) if executed
        else "The employee confirmed successful resolution of the reported issue."
    )

    row = ClosureDraftRow(
        investigation_id=investigation_id,
        issue_identification_method=encrypt_field(issue),
        problem_description=encrypt_field(problem),
        solution_provided=encrypt_field(solution),
        evidence_refs=refs,
        factuality=_factuality(issue, problem, solution, refs),
        review_state="draft",
        created_at=utcnow(),
    )
    db.add(row)
    investigation.state = transition(investigation.state, "ClosureReview")
    investigation.updated_at = utcnow()
    db.commit()
    return _contract(row)


def get_draft(db: Session, user: Principal, investigation_id: int) -> ClosureDraft:
    _owned(db, user, investigation_id)
    row = (
        db.query(ClosureDraftRow)
        .filter(ClosureDraftRow.investigation_id == investigation_id)
        .first()
    )
    if row is None:
        raise AppError("CLOSURE_NOT_FOUND", "No closure draft exists yet.", 404)
    return _contract(row)


def update_draft(
    db: Session, *, user: Principal, investigation_id: int, sections: dict
) -> ClosureDraft:
    _owned(db, user, investigation_id)
    row = (
        db.query(ClosureDraftRow)
        .filter(ClosureDraftRow.investigation_id == investigation_id)
        .first()
    )
    if row is None:
        raise AppError("CLOSURE_NOT_FOUND", "No closure draft exists yet.", 404)
    if row.review_state != "draft":
        raise AppError("CLOSURE_LOCKED", "An approved closure cannot be edited.", 409)

    for field in (
        "issue_identification_method",
        "problem_description",
        "solution_provided",
    ):
        if field in sections:
            setattr(row, field, encrypt_field(str(sections[field])[:4000]))
    row.factuality = _factuality(
        decrypt_field(row.issue_identification_method) or "",
        decrypt_field(row.problem_description) or "",
        decrypt_field(row.solution_provided) or "",
        list(row.evidence_refs or []),
    )
    db.commit()
    return _contract(row)


def approve_draft(
    db: Session, *, user: Principal, investigation_id: int
) -> ClosureDraft:
    investigation = _owned(db, user, investigation_id)
    row = (
        db.query(ClosureDraftRow)
        .filter(ClosureDraftRow.investigation_id == investigation_id)
        .first()
    )
    if row is None:
        raise AppError("CLOSURE_NOT_FOUND", "No closure draft exists yet.", 404)
    if row.review_state != "draft":
        raise AppError("CLOSURE_ALREADY_APPROVED", "This closure was already approved.", 409)
    if row.factuality and row.factuality.get("unsupported_claims"):
        raise AppError(
            code="CLOSURE_FACTUALITY_FAILED",
            message="Unsupported claims must be removed before approval.",
            status_code=409,
        )

    row.review_state = "approved"
    row.approved_by = user.subject
    row.approved_at = utcnow()
    closure = ApprovedClosure(
        source_id=f"investigation:{investigation_id}",
        issue_identification_method=decrypt_field(row.issue_identification_method) or "",
        problem_description=decrypt_field(row.problem_description) or "",
        solution_provided=decrypt_field(row.solution_provided) or "",
    )
    approval = ActionApprovalContext(
        approver=user.subject,
        decision="approved",
        approved_at=as_utc(row.approved_at),
        scope=f"closure:{investigation_id}",
        source="closure_review",
    )
    connector = get_connector(get_settings())
    try:
        result = connector.submit_closure(closure.source_id, closure, approval)
        row.submission_result = result.status
    except AppError as exc:
        # The approval and Submitted transition must not stick when the POST
        # failed: that locked the draft and removed every retry path.
        db.rollback()
        failed = (
            db.query(ClosureDraftRow)
            .filter(ClosureDraftRow.investigation_id == investigation_id)
            .first()
        )
        if failed is not None:
            failed.submission_result = f"POST_FAILED:{exc.code}"
        db.commit()
        raise
    finally:
        close_connector(connector)

    row.review_state = "exported" if result.status == "MANUAL_EXPORT_REQUIRED" else "approved"
    investigation.state = transition(investigation.state, "Submitted")
    db.commit()
    return _contract(row)


def export_text(draft: ClosureDraft) -> str:
    """Manual-entry export with exactly the three required headings, in order."""
    return (
        f"{HEADINGS[0]}\n{draft.issue_identification_method}\n\n"
        f"{HEADINGS[1]}\n{draft.problem_description}\n\n"
        f"{HEADINGS[2]}\n{draft.solution_provided}\n"
    )
