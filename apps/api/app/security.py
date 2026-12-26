"""Service-layer authorization helpers. Every ticket read passes through here."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Query, Session

from contracts import AuthorizationDecision, Principal
from policy.rbac import POLICY_VERSION

from .db import utcnow
from .models import Ticket, TicketAccess


def authorized_tickets(db: Session, user: Principal) -> Query[Ticket]:
    """Apply scope in the same statement that reads the tickets."""
    tickets = db.query(Ticket)
    if "admin" in user.roles:
        return tickets

    now = utcnow()
    grant = TicketAccess
    subject = (grant.access_type == "subject") & (grant.principal == user.subject)
    team = (grant.access_type == "team") & grant.principal.in_(user.teams)
    active = select(grant.ticket_id).where(
        subject | team,
        grant.valid_from.is_(None) | (grant.valid_from <= now),
        grant.valid_to.is_(None) | (grant.valid_to >= now),
    )
    return tickets.filter(Ticket.id.in_(active))


def allowed_ticket_ids(db: Session, user: Principal) -> set[int]:
    return {row.id for row in authorized_tickets(db, user).with_entities(Ticket.id)}


def authorization_for(user: Principal, allowed: bool, reason: str) -> AuthorizationDecision:
    return AuthorizationDecision(
        allowed=allowed,
        principal=user.subject,
        policy_version=POLICY_VERSION,
        reason=reason,
    )
