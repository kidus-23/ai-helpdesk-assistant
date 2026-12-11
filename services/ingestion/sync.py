"""Initial, incremental, and on-demand synchronization from a connector."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from apps.api.app.config import get_settings
from apps.api.app.db import utcnow
from apps.api.app.errors import AppError
from apps.api.app.models import Embedding, SyncRun, Ticket, TicketAccess, TicketEvent, User
from services.connectors.base import SourceTicket, TicketConnector
from services.connectors.mock import MockERPConnector
from services.retrieval.search import sparse_vector
from services.security.crypto import encrypt_field

MODEL = "lexical-baseline-v1"


def _hash(source: SourceTicket) -> str:
    payload = {
        "source_id": source.source_id,
        "title": source.title,
        "description": source.description,
        "status": source.status,
        "priority": source.priority,
        "version": source.version,
        "updated_at": source.source_updated_at.isoformat(),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
    ).hexdigest()


def _upsert(
    db: Session, source: SourceTicket, run_id: int, known_subjects: set[str]
) -> str:
    content_hash = _hash(source)
    current = (
        db.query(Ticket)
        .filter(
            Ticket.source_system == "mock_erp",
            Ticket.source_ticket_id == source.source_id,
        )
        .first()
    )
    if current is not None and current.content_hash == content_hash:
        current.sync_run_id = str(run_id)
        current.cached_at = utcnow()
        return "skipped"

    updated = source.source_updated_at.replace(tzinfo=None)
    fields = dict(
        title=source.title,
        description=encrypt_field(source.description),
        status=source.status,
        priority=source.priority,
        assignment_subject=source.assignment_subject,
        assignment_team=source.assignment_team,
        source_updated_at=updated,
        cached_at=utcnow(),
        raw_fields=source.raw_fields,
        sensitivity=source.sensitivity,
        content_hash=content_hash,
        sync_run_id=str(run_id),
        source_reference=f"mock://{source.source_id}",
        version=source.version,
    )

    if current is None:
        ticket = Ticket(
            source_system="mock_erp",
            source_ticket_id=source.source_id,
            source_type="mock_erp",
            **fields,
        )
        db.add(ticket)
        db.flush()
        for principal in source.ACL:
            db.add(
                TicketAccess(
                    ticket_id=ticket.id,
                    principal=principal,
                    access_type="subject" if principal in known_subjects else "team",
                    provenance=f"sync:{run_id}",
                )
            )
        db.flush()
        outcome = "created"
    else:
        for key, value in fields.items():
            setattr(current, key, value)
        # Assignment is mutable; grants derived from it must be reconciled as
        # well, otherwise the previous assignee keeps reading the ticket.
        db.query(TicketAccess).filter(
            TicketAccess.ticket_id == current.id,
            TicketAccess.provenance.like("sync:%")
            | TicketAccess.provenance.like("mock_erp:seed"),
        ).delete(synchronize_session=False)
        for principal in source.ACL:
            db.add(
                TicketAccess(
                    ticket_id=current.id,
                    principal=principal,
                    access_type="subject" if principal in known_subjects else "team",
                    provenance=f"sync:{run_id}",
                )
            )
        db.flush()
        ticket = current
        outcome = "updated"

    for event in source.events:
        exists = (
            db.query(TicketEvent)
            .filter(
                TicketEvent.ticket_id == ticket.id,
                TicketEvent.actor == event["actor"],
                TicketEvent.text == event["text"],
            )
            .first()
        )
        if exists is None:
            db.add(
                TicketEvent(
                    ticket_id=ticket.id,
                    event_type=event["event_type"],
                    actor=event["actor"],
                    text=encrypt_field(event["text"]),
                    occurred_at=event["occurred_at"].replace(tzinfo=None),
                    outcome=event["outcome"],
                    payload={"sync_run_id": str(run_id)},
                )
            )

    vector = sparse_vector(
        f"{source.title} {source.description} "
        + " ".join(event["text"] for event in source.events)
    )
    embedding = (
        db.query(Embedding)
        .filter(Embedding.entity_type == "ticket", Embedding.entity_id == ticket.id)
        .first()
    )
    if embedding is None:
        db.add(
            Embedding(
                entity_type="ticket",
                entity_id=ticket.id,
                model=MODEL,
                vector_json=vector,
                content_hash=content_hash,
                created_at=utcnow(),
            )
        )
    else:
        embedding.vector_json = vector
        embedding.content_hash = content_hash
    return outcome


def run_sync(
    db: Session,
    *,
    user,
    mode: str = "initial",
    connector: TicketConnector | None = None,
) -> SyncRun:
    connector = connector or MockERPConnector()
    settings = get_settings()
    now = datetime.now(timezone.utc).replace(tzinfo=None)

    last = (
        db.query(SyncRun)
        .filter(SyncRun.status == "completed")
        .order_by(SyncRun.finished_at.desc())
        .first()
    )
    if mode == "on_demand" and last and last.finished_at:
        elapsed = (now - last.finished_at).total_seconds()
        if elapsed < settings.erp_refresh_min_interval_seconds:
            raise AppError(
                code="SYNC_TOO_SOON",
                message="A refresh was requested too recently.",
                status_code=429,
                retry_guidance=(
                    f"Wait {settings.erp_refresh_min_interval_seconds - int(elapsed)} seconds."
                ),
            )

    run = SyncRun(
        connector=connector.name,
        scope="all" if "admin" in user.roles else user.subject,
        mode=mode,
        status="running",
        started_at=now,
        counts={},
        actor=user.subject,
    )
    db.add(run)
    db.flush()

    known_subjects = {row[0] for row in db.query(User.subject).all()}

    counts = {"created": 0, "updated": 0, "skipped": 0}
    if mode == "incremental" and last and last.cursor:
        feed = connector.list_changes(watermark=last.cursor)
        sources: list[SourceTicket] = list(feed.items)
        cursor = feed.watermark
    else:
        scope: dict[str, Any] = (
            {} if "admin" in user.roles else {"subject": user.subject, "teams": user.teams}
        )
        sources = []
        next_cursor: str | None = None
        while True:
            page = connector.list_tickets(scope, next_cursor)
            sources.extend(page.items)
            next_cursor = page.next_cursor
            if next_cursor is None:
                break
        cursor = connector.list_changes().watermark

    for source in sources:
        counts[_upsert(db, source, run.id, known_subjects)] += 1

    run.counts = counts
    run.status = "completed"
    run.finished_at = utcnow()
    run.cursor = cursor
    db.commit()
    return run
