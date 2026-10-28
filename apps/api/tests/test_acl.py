from apps.api.app.auth import _DEMO_USERS
from apps.api.app.db import SessionLocal, init_db
from apps.api.app.models import Ticket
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
