from sqlalchemy import event

from apps.api.app.db import engine


def test_queue_uses_one_scoped_ticket_read(client):
    reads = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("SELECT") and "ticket" in statement.lower():
            reads.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        response = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"})
    finally:
        event.remove(engine, "before_cursor_execute", record)
    assert response.status_code == 200
    assert len(response.json()) > 1
    assert len(reads) == 1


def _ids(response):
    return {item["source_ticket_id"] for item in response.json()}


def test_employee_sees_only_authorized_tickets(client):
    kidus = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"})
    maya = client.get("/api/v1/tickets", headers={"X-Demo-User": "maya"})

    assert kidus.status_code == 200
    assert maya.status_code == 200
    assert "INC-1001" in _ids(kidus)
    assert "INC-1004" not in _ids(kidus)
    assert "INC-1004" in _ids(maya)
    assert "INC-1001" not in _ids(maya)


def test_admin_sees_full_scope(client):
    response = client.get("/api/v1/tickets", headers={"X-Demo-User": "admin"})
    assert len(_ids(response)) == 10


def test_every_ticket_carries_provenance_and_freshness(client):
    response = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"})
    for item in response.json():
        assert item["provenance"]["source_system"] == "mock_erp"
        assert item["provenance"]["source_ticket_id"] == item["source_ticket_id"]
        assert item["source_updated_at"]
        assert item["cached_at"]
        assert item["freshness_status"] in {"fresh", "stale", "unknown"}
        assert item["authorization_decision"]["allowed"] is True
        assert item["authorization_decision"]["principal"] == "kidus"


def test_ticket_detail_includes_events_and_raw_fields(client):
    listing = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"}).json()
    ticket_id = next(item["id"] for item in listing if item["source_ticket_id"] == "INC-1001")
    detail = client.get(f"/api/v1/tickets/{ticket_id}", headers={"X-Demo-User": "kidus"})
    body = detail.json()
    assert detail.status_code == 200
    assert len(body["events"]) == 2
    assert body["raw_fields"]["category"] == "network"
    assert body["events"][0]["occurred_at"] <= body["events"][1]["occurred_at"]


def test_cross_user_detail_fails_closed(client):
    listing = client.get("/api/v1/tickets", headers={"X-Demo-User": "maya"}).json()
    ticket_id = next(item["id"] for item in listing if item["source_ticket_id"] == "INC-1004")
    response = client.get(f"/api/v1/tickets/{ticket_id}", headers={"X-Demo-User": "kidus"})
    assert response.status_code == 404
    assert response.json()["code"] == "TICKET_NOT_FOUND"
