from datetime import timedelta

from apps.api.app.auth import _DEMO_USERS
from apps.api.app.db import SessionLocal, init_db, utcnow
from apps.api.app.models import Ticket, TicketAccess
from apps.api.app.security import allowed_ticket_ids


def _source_ids(db, principal) -> set[str]:
    ids = allowed_ticket_ids(db, principal)
    if not ids:
        return set()
    rows = db.query(Ticket).filter(Ticket.id.in_(ids)).all()
    return {row.source_ticket_id for row in rows}


def test_acl_scopes_are_distinct_per_user():
    init_db()
    with SessionLocal() as db:
        kidus = _source_ids(db, _DEMO_USERS["kidus"])
        maya = _source_ids(db, _DEMO_USERS["maya"])
        admin = _source_ids(db, _DEMO_USERS["admin"])

    assert "INC-1001" in kidus
    assert "INC-1001" not in maya
    assert "INC-1004" in maya
    assert "INC-1004" not in kidus
    assert admin.issuperset(kidus | maya)


def test_expired_and_future_grants_do_not_authorize_ticket():
    with SessionLocal() as db:
        ticket = db.query(Ticket).filter_by(source_ticket_id="INC-1004").one()
        now = utcnow()
        db.add_all([
            TicketAccess(ticket_id=ticket.id, principal="kidus", access_type="subject",
                         valid_to=now - timedelta(minutes=1)),
            TicketAccess(ticket_id=ticket.id, principal="it-support", access_type="team",
                         valid_from=now + timedelta(minutes=1)),
        ])
        db.flush()
        assert ticket.id not in allowed_ticket_ids(db, _DEMO_USERS["kidus"])
        assert ticket.id in allowed_ticket_ids(db, _DEMO_USERS["maya"])
        assert ticket.id in allowed_ticket_ids(db, _DEMO_USERS["admin"])
