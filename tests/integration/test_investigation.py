from sqlalchemy import event

from apps.api.app.db import engine


def _ticket_id(client, user="kidus", source_id="INC-1001"):
    tickets = client.get("/api/v1/tickets", headers={"X-Demo-User": user}).json()
    return next(item["id"] for item in tickets if item["source_ticket_id"] == source_id)


def _start(client, symptoms="VPN disconnects after wake with VPN-4042"):
    return client.post(
        "/api/v1/investigations",
        json={
            "ticket_id": _ticket_id(client),
            "symptoms": symptoms,
            "environment": "Windows 11",
        },
        headers={"X-Demo-User": "kidus"},
    )


def test_oidc_user_can_start_and_list_investigations(client):
    from apps.api.app.auth import get_current_user
    from apps.api.app.main import app
    from contracts import Principal

    principal = Principal(
        subject="aad-1234-oid-guid",
        display_name="Ada Employee",
        roles=["admin"],
        teams=["it-support"],
        auth_mode="oidc",
    )
    app.dependency_overrides[get_current_user] = lambda: principal
    try:
        ticket_id = next(
            item["id"]
            for item in client.get("/api/v1/tickets").json()
            if item["source_ticket_id"] == "INC-1001"
        )
        started = client.post(
            "/api/v1/investigations",
            json={
                "ticket_id": ticket_id,
                "symptoms": "VPN disconnects after wake",
                "environment": "Windows 11",
            },
        )
        listed = client.get("/api/v1/investigations")
    finally:
        app.dependency_overrides.clear()

    assert started.status_code == 200
    assert listed.status_code == 200
    assert any(item["id"] == started.json()["id"] for item in listed.json())


def test_investigation_produces_labeled_suggestions(client):
    response = _start(client)
    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "AwaitingEmployee"
    assert body["suggestions"]
    origins = {item["origin"] for item in body["suggestions"]}
    assert origins <= {"historical_evidence", "generated_alternative"}
    historical = [item for item in body["suggestions"] if item["origin"] == "historical_evidence"]
    assert historical
    assert historical[0]["evidence"], "historical suggestions need citations"
    assert "Ranked features" in historical[0]["rationale"]


def test_detail_loads_evidence_for_all_suggestions_in_one_query(client):
    started = _start(client).json()
    assert len(started["suggestions"]) > 1
    reads = []

    def record(conn, cursor, statement, parameters, context, executemany):
        if statement.startswith("SELECT") and "FROM suggestion_evidence" in statement:
            reads.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        detail = client.get(
            f"/api/v1/investigations/{started['id']}", headers={"X-Demo-User": "kidus"}
        )
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert detail.status_code == 200
    assert detail.json()["suggestions"] == started["suggestions"]
    assert len(reads) == 1


def test_generated_alternatives_are_labeled_and_low_confidence(client):
    body = _start(client).json()
    generated = [item for item in body["suggestions"] if item["origin"] == "generated_alternative"]
    for item in generated:
        assert item["confidence"] <= 0.25
        assert item["label"].startswith("Generated alternative")


def test_failed_steps_are_not_repeated_without_new_rationale(client):
    investigation = _start(client).json()
    base = f"/api/v1/investigations/{investigation['id']}/steps"
    first = client.post(
        base,
        json={"planned_action": "Restart the VPN adapter", "status": "failed"},
        headers={"X-Demo-User": "kidus"},
    )
    assert first.status_code == 200
    repeated = client.post(
        base,
        json={"planned_action": "Restart the VPN adapter", "status": "failed"},
        headers={"X-Demo-User": "kidus"},
    )
    assert repeated.status_code == 409
    assert repeated.json()["code"] == "REPEATED_FAILED_STEP"

    justified = client.post(
        base,
        json={
            "planned_action": "Restart the VPN adapter",
            "status": "executed",
            "new_rationale": "Power management setting changed since the first attempt",
        },
        headers={"X-Demo-User": "kidus"},
    )
    assert justified.status_code == 200


def test_confirming_success_enables_closure_state(client):
    investigation = _start(client).json()
    finished = client.post(
        f"/api/v1/investigations/{investigation['id']}/steps",
        json={"planned_action": "Confirm the fix with the user", "confirm_success": True},
        headers={"X-Demo-User": "kidus"},
    )
    assert finished.status_code == 200
    assert finished.json()["state"] == "SuccessConfirmed"


def test_cross_user_investigation_is_denied(client):
    investigation = _start(client).json()
    response = client.get(
        f"/api/v1/investigations/{investigation['id']}",
        headers={"X-Demo-User": "maya"},
    )
    assert response.status_code == 404


def test_investigation_on_out_of_scope_ticket_is_denied(client):
    ticket_id = _ticket_id(client, "maya", "INC-1004")
    response = client.post(
        "/api/v1/investigations",
        json={"ticket_id": ticket_id, "symptoms": "Teams audio cuts out"},
        headers={"X-Demo-User": "kidus"},
    )
    assert response.status_code == 404
