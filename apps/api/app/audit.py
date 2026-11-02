"""Append-oriented audit event emission with policy metadata."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from policy.rbac import POLICY_VERSION

from .db import utcnow
from .models import AuditEvent


def emit(
    db: Session,
    *,
    correlation_id: str,
    actor: str,
    action: str,
    resource: str,
    decision: str,
    metadata: dict[str, Any] | None = None,
) -> AuditEvent:
    event = AuditEvent(
        correlation_id=correlation_id,
        actor=actor,
        action=action,
        resource=resource,
        decision=decision,
        policy_version=POLICY_VERSION,
        event_metadata=metadata or {},
        created_at=utcnow(),
    )
    db.add(event)
    return event
