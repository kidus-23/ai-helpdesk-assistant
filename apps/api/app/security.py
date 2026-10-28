"""Service-layer authorization helpers. Every ticket read passes through here."""

from __future__ import annotations

from sqlalchemy.orm import Session

from contracts import AuthorizationDecision, Principal
from policy.rbac import POLICY_VERSION

from .db import utcnow
from .models import Ticket, TicketAccess


def allowed_ticket_ids(db: Session, user: Principal) -> set[int]:
    """Resolve the ticket scope granted to a principal, fail-closed."""
    if "admin" in user.roles:
        return {row[0] for row in db.query(Ticket.id).all()}

    now = utcnow()
    grants = db.query(TicketAccess).all()
    allowed: set[int] = set()
    for grant in grants:
        valid_from = grant.valid_from
        valid_to = grant.valid_to
        if valid_from and valid_from > now:
            continue
        if valid_to and valid_to < now:
            continue
        if grant.principal == user.subject and grant.access_type == "subject":
            allowed.add(grant.ticket_id)
        elif grant.principal in user.teams and grant.access_type == "team":
            allowed.add(grant.ticket_id)
    return allowed


def authorization_for(user: Principal, allowed: bool, reason: str) -> AuthorizationDecision:
    return AuthorizationDecision(
        allowed=allowed,
        principal=user.subject,
        policy_version=POLICY_VERSION,
        reason=reason,
    )
