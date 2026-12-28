"""ORM-to-contract mapping. Freshness and authorization are computed per request."""

from __future__ import annotations

from contracts import (
    AuthorizationDecision,
    Provenance,
    TicketDetail,
    TicketEvent,
    TicketSummary,
)
from policy import freshness_status

from .config import get_settings
from .db import as_utc
from .models import Ticket
from services.security.crypto import decrypt_field


def _provenance(ticket: Ticket) -> Provenance:
    return Provenance(
        source_system=ticket.source_system,
        source_ticket_id=ticket.source_ticket_id,
        source_type=ticket.source_type,
        cached_at=as_utc(ticket.cached_at),
        import_run_id=str(ticket.import_run_id) if ticket.import_run_id else None,
        sync_run_id=str(ticket.sync_run_id) if ticket.sync_run_id else None,
        parser_version=ticket.parser_version,
        source_reference=ticket.source_reference,
    )


def _freshness(ticket: Ticket) -> str:
    return freshness_status(
        as_utc(ticket.source_updated_at),
        as_utc(ticket.cached_at),
        max_age_seconds=get_settings().freshness_max_age_seconds,
    )


def ticket_summary(ticket: Ticket, decision: AuthorizationDecision) -> TicketSummary:
    return TicketSummary(
        id=str(ticket.id),
        source_ticket_id=ticket.source_ticket_id,
        title=ticket.title,
        status=ticket.status,
        priority=ticket.priority,
        assignment_subject=ticket.assignment_subject,
        assignment_team=ticket.assignment_team,
        source_type=ticket.source_type,
        source_updated_at=as_utc(ticket.source_updated_at),
        cached_at=as_utc(ticket.cached_at),
        freshness_status=_freshness(ticket),
        provenance=_provenance(ticket),
        authorization_decision=decision,
    )


def ticket_detail(ticket: Ticket, decision: AuthorizationDecision) -> TicketDetail:
    events = [
        TicketEvent(
            id=str(event.id),
            event_type=event.event_type,
            actor=event.actor,
            text=decrypt_field(event.text) or "",
            occurred_at=as_utc(event.occurred_at),
            outcome=event.outcome,
        )
        for event in sorted(ticket.events, key=lambda item: item.occurred_at)
    ]
    return TicketDetail(
        **ticket_summary(ticket, decision).model_dump(),
        description=decrypt_field(ticket.description) or "",
        raw_fields=ticket.raw_fields or {},
        events=events,
    )
