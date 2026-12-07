"""Guarded question answering scoped to one assigned investigation."""

from __future__ import annotations

from sqlalchemy.orm import Session

from apps.api.app.config import Settings
from apps.api.app.models import Suggestion, Ticket
from contracts import Principal
from services.model_gateway.guard import (
    filter_evidence,
    guard_prompt,
    sanitize_output,
)
from services.model_gateway.provider import resolve_provider
from services.retrieval.search import search_tickets
from services.security.crypto import decrypt_field

from .orchestrator import _investigation as owned_investigation


def ask(
    db: Session,
    *,
    user: Principal,
    investigation_id: int,
    question: str,
    settings: Settings,
) -> dict:
    investigation = owned_investigation(db, user, investigation_id)
    ticket = db.query(Ticket).filter(Ticket.id == investigation.ticket_id).first()
    ticket_context = (
        f"{ticket.title if ticket else ''} {(decrypt_field(ticket.description) or '') if ticket else ''} "
        f"{investigation.symptoms or ''} {investigation.environment or ''}"
    )
    titles = [
        row[0]
        for row in db.query(Suggestion.label)
        .filter(Suggestion.investigation_id == investigation_id)
        .all()
    ]

    decision = guard_prompt(question, ticket_context=ticket_context, evidence_titles=titles)
    if not decision.allowed:
        return {
            "blocked": True,
            "code": decision.code,
            "reason": decision.reason,
            "answer": None,
        }

    evidence = filter_evidence(
        db,
        user,
        search_tickets(db, user, f"{investigation.symptoms} {question}", limit=5),
    )
    provider, _ = resolve_provider(settings)
    answer = sanitize_output(provider.generate(decision.sanitized_prompt, evidence))
    return {
        "blocked": False,
        "code": "ALLOWED",
        "reason": decision.reason,
        "answer": answer,
        "provider": provider.name,
        "evidence_count": len(evidence),
    }
