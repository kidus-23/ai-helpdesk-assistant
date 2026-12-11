from dataclasses import replace
from datetime import datetime

from apps.api.app.db import SessionLocal, init_db
from apps.api.app.models import Embedding, Ticket, TicketAccess
from services.connectors.base import SourceTicket
from services.ingestion.sync import _upsert, run_sync
from apps.api.app.auth import _DEMO_USERS


def test_initial_sync_is_idempotent_and_indexes_vectors():
    init_db()
    with SessionLocal() as db:
        first = run_sync(db, user=_DEMO_USERS["kidus"], mode="initial")
        scoped = first.counts["updated"]
        assert first.status == "completed"
        assert 0 < scoped < db.query(Ticket).count()
        assert db.query(Embedding).filter(Embedding.entity_type == "ticket").count() >= scoped

        second = run_sync(db, user=_DEMO_USERS["kidus"], mode="initial")
        assert second.counts["skipped"] == scoped
        assert db.query(Ticket).count() == 10


def test_sync_reassignment_replaces_stale_grants():
    init_db()
    source = SourceTicket(
        source_id="SYNC-9001",
        title="Shared mailbox",
        description="original",
        status="assigned",
        priority="normal",
        assignment_subject="kidus",
        assignment_team="it-support",
        source_updated_at=datetime(2026, 1, 1),
        ACL=("kidus", "it-support"),
    )
    with SessionLocal() as db:
        assert (
            _upsert(db, source, run_id=1, known_subjects={"kidus", "maya", "admin"})
            == "created"
        )
        reassigned = replace(
            source,
            description="updated",
            assignment_subject="maya",
            ACL=("maya", "it-support"),
            version=2,
        )
        assert (
            _upsert(db, reassigned, run_id=2, known_subjects={"kidus", "maya", "admin"})
            == "updated"
        )
        ticket = (
            db.query(Ticket).filter(Ticket.source_ticket_id == "SYNC-9001").first()
        )
        grants = {
            row[0]
            for row in db.query(TicketAccess.principal).filter(
                TicketAccess.ticket_id == ticket.id
            ).all()
        }
        assert grants == {"maya", "it-support"}
        assert "kidus" not in grants


def test_incremental_sync_uses_watermark_without_duplicates():
    init_db()
    with SessionLocal() as db:
        first = run_sync(db, user=_DEMO_USERS["kidus"], mode="initial")
        second = run_sync(db, user=_DEMO_USERS["kidus"], mode="incremental")
        assert second.cursor == first.cursor
        assert db.query(Ticket).count() == 10


def test_on_demand_refresh_is_rate_limited(client):
    first = client.post(
        "/api/v1/sync-runs", json={"mode": "initial"}, headers={"X-Demo-User": "kidus"}
    )
    assert first.status_code == 200
    second = client.post(
        "/api/v1/sync-runs", json={"mode": "on_demand"}, headers={"X-Demo-User": "kidus"}
    )
    assert second.status_code == 429
    assert second.json()["code"] == "SYNC_TOO_SOON"
