from datetime import datetime, timedelta, timezone

from apps.api.app.db import SessionLocal, init_db
from apps.api.app.models import Ticket


def test_old_cache_is_reported_as_stale(client):
    init_db()
    with SessionLocal() as db:
        ticket = (
            db.query(Ticket).filter(Ticket.source_ticket_id == "INC-1001").first()
        )
        old = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=2)
        ticket.source_updated_at = old
        ticket.cached_at = old
        db.commit()

    response = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"})
    item = next(x for x in response.json() if x["source_ticket_id"] == "INC-1001")
    assert item["freshness_status"] == "stale"
