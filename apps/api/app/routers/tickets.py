"""Authorized ticket reads. Every response includes provenance and freshness."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from contracts import Principal, TicketDetail, TicketSummary
from sqlalchemy.orm import Session, defer

from ..audit import emit
from ..auth import require_permission
from ..db import get_db
from ..errors import AppError
from ..models import Ticket
from ..security import authorized_tickets, authorization_for
from ..serializers import ticket_detail, ticket_summary

router = APIRouter(prefix="/tickets", tags=["tickets"])

read_tickets = require_permission("ticket:read")


def _correlation(request: Request) -> str:
    return getattr(request.state, "correlation_id", "unknown")


@router.get("", response_model=list[TicketSummary])
def list_tickets(
    request: Request,
    user: Principal = Depends(read_tickets),
    db: Session = Depends(get_db),
) -> list[TicketSummary]:
    tickets = (
        authorized_tickets(db, user)
        .options(defer(Ticket.description), defer(Ticket.raw_fields))
        .order_by(Ticket.source_updated_at.desc(), Ticket.id.desc())
        .all()
    )
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="ticket.list",
        resource="ticket-collection",
        decision="allowed",
        metadata={"scope_size": len(tickets), "policy": "subject-or-team-grant"},
    )
    db.commit()
    decision = authorization_for(user, True, "subject assignment or team grant")
    return [ticket_summary(ticket, decision) for ticket in tickets]


@router.get("/{ticket_id}", response_model=TicketDetail)
def get_ticket(
    ticket_id: int,
    request: Request,
    user: Principal = Depends(read_tickets),
    db: Session = Depends(get_db),
) -> TicketDetail:
    ticket = authorized_tickets(db, user).filter(Ticket.id == ticket_id).first()
    if ticket is None:
        emit(
            db,
            correlation_id=_correlation(request),
            actor=user.subject,
            action="ticket.read",
            resource=f"ticket:{ticket_id}",
            decision="denied",
            metadata={"reason": "not-found-or-out-of-scope"},
        )
        db.commit()
        raise AppError(
            code="TICKET_NOT_FOUND",
            message="The ticket does not exist or is outside your assignment scope.",
            status_code=404,
        )

    decision = authorization_for(user, True, "subject assignment or team grant")
    detail = ticket_detail(ticket, decision)
    emit(
        db,
        correlation_id=_correlation(request),
        actor=user.subject,
        action="ticket.read",
        resource=f"ticket:{ticket.source_ticket_id}",
        decision="allowed",
        metadata={"freshness": detail.freshness_status},
    )
    db.commit()
    return detail
