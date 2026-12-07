"""Database engine, sessions, and idempotent prototype seeding."""

from __future__ import annotations

from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from services.connectors.mock import MockERPConnector
from services.security.crypto import encrypt_field

from .config import get_settings
from .models import Base, Ticket, TicketAccess, TicketEvent, User

settings = get_settings()
engine = create_engine(
    settings.database_url,
    connect_args={"check_same_thread": False} if settings.database_url.startswith("sqlite") else {},
    future=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def utcnow() -> datetime:
    """Naive UTC value for portable SQLite storage."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def seed(db: Session) -> None:
    if db.query(User).count():
        return

    db.add_all(
        [
            User(
                subject="kidus",
                display_name="Kidus",
                roles=["employee"],
                teams=["it-support"],
            ),
            User(
                subject="maya",
                display_name="Maya",
                roles=["employee"],
                teams=["it-support"],
            ),
            User(
                subject="admin",
                display_name="Support Lead",
                roles=["support_lead", "admin"],
                teams=["it-support"],
            ),
        ]
    )
    db.flush()

    connector = MockERPConnector()
    known_subjects = {"kidus", "maya", "admin"}
    for source in connector.list_tickets({}).items:
        ticket = Ticket(
            source_system=connector.name,
            source_ticket_id=source.source_id,
            version=source.version,
            title=source.title,
            description=encrypt_field(source.description),
            status=source.status,
            priority=source.priority,
            assignment_subject=source.assignment_subject,
            assignment_team=source.assignment_team,
            source_type="mock_erp",
            source_updated_at=source.source_updated_at.replace(tzinfo=None),
            cached_at=utcnow(),
            raw_fields=source.raw_fields,
            sensitivity=source.sensitivity,
            content_hash=f"seed:{source.source_id}",
            source_reference=f"mock://{source.source_id}",
        )
        db.add(ticket)
        db.flush()
        for principal in source.ACL:
            db.add(
                TicketAccess(
                    ticket_id=ticket.id,
                    principal=principal,
                    access_type="subject" if principal in known_subjects else "team",
                    provenance="mock_erp:seed",
                )
            )
        for event in source.events:
            db.add(
                TicketEvent(
                    ticket_id=ticket.id,
                    event_type=event["event_type"],
                    actor=event["actor"],
                    text=encrypt_field(event["text"]),
                    occurred_at=event["occurred_at"].replace(tzinfo=None),
                    outcome=event["outcome"],
                    payload={},
                )
            )
    db.commit()


def init_db() -> None:
    if settings.database_url.startswith("sqlite:///"):
        db_path = Path(settings.database_url.replace("sqlite:///", ""))
        db_path.parent.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        seed(db)
