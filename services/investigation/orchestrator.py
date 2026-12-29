"""Deterministic investigation orchestration over authorized evidence."""

from __future__ import annotations

from datetime import timedelta
from typing import Any

from collections import defaultdict

from sqlalchemy import update
from sqlalchemy.orm import Session

from apps.api.app.config import get_settings
from apps.api.app.db import as_utc, utcnow
from apps.api.app.errors import AppError
from apps.api.app.models import (
    ActionApproval,
    Investigation,
    InvestigationStep,
    Suggestion,
    SuggestionEvidence,
    Ticket,
    User,
)
from apps.api.app.security import authorized_tickets
from contracts import (
    AuthorizationDecision,
    EvidenceCard,
    Investigation as InvestigationContract,
    InvestigationStep as StepContract,
    Principal,
    Suggestion as SuggestionContract,
)
from policy import POLICY_VERSION, require as require_permission
from services.model_gateway.guard import filter_evidence, guard_prompt, sanitize_untrusted
from services.security.crypto import decrypt_field, encrypt_field
from services.model_gateway.provider import resolve_provider
from services.retrieval.search import search_tickets

from .state import transition
from .tools import execute_tool


def ensure_local_user(db: Session, user: Principal) -> User:
    """Provision the local user record for an authenticated principal.

    Only the three seeded demo subjects had rows, so every real OIDC user
    could list tickets but was rejected by every investigation endpoint.
    """
    row = db.query(User).filter(User.subject == user.subject).first()
    if row is None:
        row = User(
            subject=user.subject,
            display_name=user.display_name or user.subject,
            tenant=user.tenant or "local-dev",
            roles=list(user.roles),
            teams=list(user.teams),
            status="active",
        )
        db.add(row)
        db.flush()
    return row


def _investigation(db: Session, user: Principal, investigation_id: int) -> Investigation:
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


def _step_contract(step: InvestigationStep) -> StepContract:
    return StepContract(
        id=str(step.id),
        seq=step.seq,
        hypothesis=step.hypothesis or "",
        planned_action=step.planned_action or "",
        approval_required=bool(step.approval_required),
        risk_class=step.risk_class,
        status=step.status,
        outcome=decrypt_field(step.outcome),
        error=step.error,
        evidence_ids=list(step.evidence_ids or []),
    )


def _suggestion_contract(
    suggestion: Suggestion, evidence: list[SuggestionEvidence]
) -> SuggestionContract:
    cards = []
    for item in evidence:
        cards.append(
            EvidenceCard(
                entity_type=item.entity_type,
                entity_id=str(item.entity_id),
                title=f"Evidence {item.entity_id}",
                excerpt=decrypt_field(item.excerpt) or "",
                citation_offset=item.citation_offset,
                success_count=0,
                failure_count=0,
                relevance=item.relevance,
                confidence=float(suggestion.confidence),
                rationale=suggestion.rationale,
                features=dict(suggestion.features or {}),
            )
        )
    return SuggestionContract(
        id=str(suggestion.id),
        label=suggestion.label,
        origin=suggestion.origin,
        rank=suggestion.rank,
        confidence=float(suggestion.confidence),
        rationale=suggestion.rationale,
        evidence=cards,
        status=suggestion.status,
    )


def investigation_contract(db: Session, investigation: Investigation) -> InvestigationContract:
    steps = (
        db.query(InvestigationStep)
        .filter(InvestigationStep.investigation_id == investigation.id)
        .order_by(InvestigationStep.seq)
        .all()
    )
    suggestions = (
        db.query(Suggestion)
        .filter(Suggestion.investigation_id == investigation.id)
        .order_by(Suggestion.rank)
        .all()
    )
    evidence_by_suggestion: dict[int, list[SuggestionEvidence]] = defaultdict(list)
    if suggestions:
        evidence = (
            db.query(SuggestionEvidence)
            .filter(SuggestionEvidence.suggestion_id.in_([item.id for item in suggestions]))
            .order_by(SuggestionEvidence.id)
        )
        for item in evidence:
            evidence_by_suggestion[item.suggestion_id].append(item)
    return InvestigationContract(
        id=str(investigation.id),
        ticket_id=str(investigation.ticket_id),
        state=investigation.state,
        symptoms=investigation.symptoms or "",
        environment=investigation.environment or "",
        steps=[_step_contract(step) for step in steps],
        suggestions=[_suggestion_contract(item, evidence_by_suggestion[item.id]) for item in suggestions],
        started_at=as_utc(investigation.started_at),
        updated_at=as_utc(investigation.updated_at),
        closed_at=as_utc(investigation.closed_at),
    )


def start_investigation(
    db: Session,
    *,
    user: Principal,
    ticket_id: int,
    symptoms: str,
    environment: str,
) -> InvestigationContract:
    ticket = authorized_tickets(db, user).filter(Ticket.id == ticket_id).first()
    if ticket is None:
        raise AppError(
            "TICKET_NOT_FOUND",
            "The ticket does not exist or is outside your assignment scope.",
            404,
        )

    provider, routing = resolve_provider(get_settings())
    investigation = Investigation(
        ticket_id=ticket_id,
        user_id=ensure_local_user(db, user).id,
        state="GatheringContext",
        symptoms=symptoms,
        environment=environment,
        policy_context={
            "policy_version": POLICY_VERSION,
            "authorization": AuthorizationDecision(
                allowed=True,
                principal=user.subject,
                policy_version=POLICY_VERSION,
                reason="ticket scope verified before investigation",
            ).model_dump(),
        },
        model_routing={
            "provider": provider.name,
            "decision": routing.reason,
            "redact": routing.redact,
        },
        started_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(investigation)
    db.flush()

    for state in ("HistoricalSearch", "SimilarSearch", "InternalRAG", "Propose"):
        investigation.state = transition(investigation.state, state)

    description = decrypt_field(ticket.description) or ""
    query = f"{symptoms} {ticket.title} {description}"
    evidence = filter_evidence(db, user, search_tickets(db, user, query, limit=8))
    decision = guard_prompt(symptoms, ticket_context=f"{ticket.title} {description}")
    if not decision.allowed:
        investigation.policy_context["prompt_guard"] = {
            "code": decision.code,
            "reason": decision.reason,
        }
    safe_prompt = decision.sanitized_prompt or sanitize_untrusted(symptoms)

    for rank, card in enumerate(evidence[:5], start=1):
        suggestion = Suggestion(
            investigation_id=investigation.id,
            label=card.title,
            origin="historical_evidence",
            rank=rank,
            features=card.features,
            confidence=card.confidence,
            rationale=card.rationale,
            status="proposed",
            evidence_ids=[],
        )
        db.add(suggestion)
        db.flush()
        source = (
            db.query(Ticket)
            .filter(Ticket.id == int(card.entity_id))
            .first()
        )
        item = SuggestionEvidence(
            suggestion_id=suggestion.id,
            entity_type="ticket",
            entity_id=int(card.entity_id),
            excerpt=encrypt_field(card.excerpt),
            citation_offset=card.citation_offset,
            relevance=card.relevance,
            authorization_snapshot=user.model_dump(),
            created_at=utcnow(),
        )
        db.add(item)
        db.flush()
        suggestion.evidence_ids = [str(item.id)]
        if source is not None:
            suggestion.label = f"{source.source_ticket_id} — {source.title}"

    if evidence and len(evidence) < 5 and decision.allowed:
        for offset in range(1, 3):
            text = provider.generate(safe_prompt, evidence)
            db.add(
                Suggestion(
                    investigation_id=investigation.id,
                    label=f"Generated alternative {offset}: verify with the user",
                    origin="generated_alternative",
                    rank=len(evidence) + offset,
                    features={"generated": 1.0},
                    confidence=0.25,
                    rationale=text,
                    status="proposed",
                    evidence_ids=[],
                )
            )
    if not evidence:
        investigation.policy_context["insufficient_evidence"] = (
            "No authorized historical record supports a suggestion."
        )

    db.add(
        InvestigationStep(
            investigation_id=investigation.id,
            seq=1,
            hypothesis="Recorded cases may explain the reported symptoms.",
            planned_action="Review the top evidence card and confirm the error code with the user.",
            approval_required=False,
            risk_class="read_only",
            status="pending",
            evidence_ids=[],
            created_at=utcnow(),
        )
    )
    investigation.state = transition(investigation.state, "AwaitingEmployee")
    investigation.updated_at = utcnow()
    db.commit()
    return investigation_contract(db, investigation)


def _prepare_for_action(investigation: Investigation) -> None:
    if investigation.state == "RecordResult":
        investigation.state = transition(investigation.state, "Propose")
        investigation.state = transition(investigation.state, "AwaitingEmployee")


def record_step(
    db: Session,
    *,
    user: Principal,
    investigation_id: int,
    payload: dict[str, Any],
) -> InvestigationContract:
    investigation = _investigation(db, user, investigation_id)
    risk_class = payload.get("risk_class", "read_only")
    if risk_class not in {"read_only", "modifying"}:
        raise AppError("INVALID_RISK_CLASS", "Unknown risk class.", 422)

    failed_actions = {
        step.planned_action
        for step in investigation.steps
        if step.status == "failed"
    }
    planned = str(payload.get("planned_action", ""))
    if planned in failed_actions and not payload.get("new_rationale"):
        raise AppError(
            code="REPEATED_FAILED_STEP",
            message="This step already failed; provide a new rationale to retry it.",
            status_code=409,
        )

    _prepare_for_action(investigation)
    requires_approval = risk_class == "modifying"
    step = InvestigationStep(
        investigation_id=investigation.id,
        seq=max((item.seq for item in investigation.steps), default=0) + 1,
        hypothesis=str(payload.get("hypothesis", "")),
        planned_action=planned,
        approval_required=requires_approval,
        risk_class=risk_class,
        status="pending",
        evidence_ids=list(payload.get("evidence_ids", [])),
        created_at=utcnow(),
    )
    db.add(step)
    db.flush()

    if requires_approval:
        if investigation.state != "AwaitingApproval":
            investigation.state = transition(investigation.state, "AwaitingApproval")
        approval = ActionApproval(
            investigation_id=investigation.id,
            step_id=step.id,
            action_intent=planned,
            parameters=payload.get("parameters", {}),
            risk_class="modifying",
            decision="pending",
            expires_at=utcnow() + timedelta(minutes=5),
            requested_at=utcnow(),
        )
        db.add(approval)
        investigation.updated_at = utcnow()
        db.commit()
        return investigation_contract(db, investigation)

    result = execute_tool(
        "diagnostics.echo", {"value": payload.get("outcome", planned)}
    )
    investigation.state = transition(investigation.state, "ExecutingReadOnly")
    investigation.state = transition(investigation.state, "RecordResult")
    step.status = str(payload.get("status", "executed"))
    step.outcome = encrypt_field(result["result"])
    if payload.get("confirm_success"):
        investigation.state = transition(investigation.state, "SuccessConfirmed")
    else:
        investigation.state = transition(investigation.state, "AwaitingEmployee")
    investigation.updated_at = utcnow()
    db.commit()
    return investigation_contract(db, investigation)


def decide_approval(
    db: Session,
    *,
    user: Principal,
    approval_id: int,
    decision: str,
) -> InvestigationContract:
    if decision not in {"approved", "denied"}:
        raise AppError("INVALID_DECISION", "Decision must be approved or denied.", 422)
    try:
        require_permission(user.roles, "action:execute_modifying")
    except PermissionError as exc:
        raise AppError("PERMISSION_DENIED", str(exc), 403) from exc

    approval = db.query(ActionApproval).filter(ActionApproval.id == approval_id).first()
    if approval is None:
        raise AppError("APPROVAL_NOT_FOUND", "No approval request has that id.", 404)
    investigation = _investigation(db, user, approval.investigation_id)

    # Claim the approval in one conditional update. Two concurrent decisions
    # must not both execute the modifying tool for the same request.
    claimed = db.execute(
        update(ActionApproval)
        .where(
            ActionApproval.id == approval_id,
            ActionApproval.decision == "pending",
        )
        .values(decision=decision, decided_at=utcnow(), approver=user.subject)
    )
    if claimed.rowcount != 1:
        db.rollback()
        raise AppError("APPROVAL_ALREADY_DECIDED", "This request is already decided.", 409)

    if approval.expires_at is not None and approval.expires_at < utcnow():
        # An expired request must be closed, not left pending forever: the
        # investigation would stay in AwaitingApproval and no further step
        # could be recorded.
        approval.decision = "denied"
        approval.decided_at = utcnow()
        approval.approver = "system"
        approval.result = {"reason": "Approval request expired"}
        step = db.query(InvestigationStep).filter(InvestigationStep.id == approval.step_id).first()
        if step is not None:
            step.status = "skipped"
            step.error = "Approval request expired"
        investigation.state = transition(investigation.state, "AwaitingEmployee")
        investigation.updated_at = utcnow()
        db.commit()
        raise AppError("APPROVAL_EXPIRED", "This approval request has expired.", 409)

    step = (
        db.query(InvestigationStep).filter(InvestigationStep.id == approval.step_id).first()
    )
    approval.decision = decision
    approval.decided_at = utcnow()
    if decision == "denied":
        approval.approver = user.subject
        approval.result = {"reason": "Explicitly denied by the employee"}
        if step is not None:
            step.status = "skipped"
            step.error = f"Action denied by {user.subject}"
        investigation.state = transition(investigation.state, "AwaitingEmployee")
    else:
        approval.approver = user.subject
        try:
            result = execute_tool(
                "ticket.update_field",
                approval.parameters or {},
                approved=True,
                approver=user.subject,
            )
        except Exception:
            db.rollback()
            raise
        approval.result = result
        if step is not None:
            step.status = "executed"
            step.outcome = encrypt_field(result["result"])
        investigation.state = transition(investigation.state, "ExecutingApproved")
        investigation.state = transition(investigation.state, "RecordResult")
        investigation.state = transition(investigation.state, "AwaitingEmployee")
    investigation.updated_at = utcnow()
    db.commit()
    return investigation_contract(db, investigation)
