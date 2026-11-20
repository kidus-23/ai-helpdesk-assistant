from apps.api.app.db import SessionLocal, init_db
from apps.api.app.models import Embedding, Ticket
from services.ingestion.sync import run_sync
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
