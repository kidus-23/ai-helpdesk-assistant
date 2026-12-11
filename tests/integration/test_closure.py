HEADINGS = [
    "Issue Identification Method",
    "Problem Description",
    "Solution Provided",
]


def _ticket_id(client):
    tickets = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"}).json()
    return next(item["id"] for item in tickets if item["source_ticket_id"] == "INC-1001")


def _confirmed_investigation(client):
    started = client.post(
        "/api/v1/investigations",
        json={
            "ticket_id": _ticket_id(client),
            "symptoms": "VPN disconnects after laptop wake with VPN-4042",
            "environment": "Windows 11",
        },
        headers={"X-Demo-User": "kidus"},
    ).json()
    client.post(
        f"/api/v1/investigations/{started['id']}/steps",
        json={"planned_action": "Confirm resolution with the user", "confirm_success": True},
        headers={"X-Demo-User": "kidus"},
    )
    return started["id"]


def test_closure_is_blocked_until_success_confirmed(client):
    started = client.post(
        "/api/v1/investigations",
        json={"ticket_id": _ticket_id(client), "symptoms": "VPN drops after wake"},
        headers={"X-Demo-User": "kidus"},
    ).json()
    response = client.post(
        f"/api/v1/investigations/{started['id']}/closure-draft",
        headers={"X-Demo-User": "kidus"},
    )
    assert response.status_code == 409
    assert response.json()["code"] == "CLOSURE_BLOCKED"


def test_draft_has_exact_sections_and_export_headings(client):
    investigation_id = _confirmed_investigation(client)
    created = client.post(
        f"/api/v1/investigations/{investigation_id}/closure-draft",
        headers={"X-Demo-User": "kidus"},
    )
    assert created.status_code == 200
    draft = created.json()
    assert draft["review_state"] == "draft"
    assert draft["issue_identification_method"]
    assert draft["problem_description"]
    assert draft["solution_provided"]

    exported = client.get(
        f"/api/v1/closures/{investigation_id}/export", headers={"X-Demo-User": "kidus"}
    )
    assert exported.status_code == 200
    lines = [line for line in exported.text.splitlines() if line.strip()]
    found = [line for line in lines if line in HEADINGS]
    assert found == HEADINGS
    assert exported.text.count("Issue Identification Method") == 1


def test_factuality_blocks_unsupported_claim_until_edited(client):
    investigation_id = _confirmed_investigation(client)
    client.post(
        f"/api/v1/investigations/{investigation_id}/closure-draft",
        headers={"X-Demo-User": "kidus"},
    )
    client.patch(
        f"/api/v1/closures/{investigation_id}",
        json={"solution_provided": "This always fixes the issue."},
        headers={"X-Demo-User": "kidus"},
    )
    denied = client.post(
        f"/api/v1/closures/{investigation_id}/approve",
        headers={"X-Demo-User": "kidus"},
    )
    assert denied.status_code == 409
    assert denied.json()["code"] == "CLOSURE_FACTUALITY_FAILED"

    client.patch(
        f"/api/v1/closures/{investigation_id}",
        json={"solution_provided": "Verified with the user after power saving was disabled."},
        headers={"X-Demo-User": "kidus"},
    )
    approved = client.post(
        f"/api/v1/closures/{investigation_id}/approve",
        headers={"X-Demo-User": "kidus"},
    )
    assert approved.status_code == 200
    body = approved.json()
    assert body["review_state"] == "exported"
    assert body["submission_result"] == "MANUAL_EXPORT_REQUIRED"


def test_approval_is_recorded_and_no_erp_mutation_occurs(client):
    investigation_id = _confirmed_investigation(client)
    client.post(
        f"/api/v1/investigations/{investigation_id}/closure-draft",
        headers={"X-Demo-User": "kidus"},
    )
    approved = client.post(
        f"/api/v1/closures/{investigation_id}/approve",
        headers={"X-Demo-User": "kidus"},
    ).json()
    assert approved["submission_result"] == "MANUAL_EXPORT_REQUIRED"
    draft = client.get(
        f"/api/v1/closures/{investigation_id}", headers={"X-Demo-User": "kidus"}
    ).json()
    assert draft["review_state"] == "exported"


def test_failed_post_keeps_draft_editable(client, monkeypatch):
    from apps.api.app.errors import AppError
    from services.investigation import closure

    class FlakyConnector:
        calls = 0

        def submit_closure(self, *args, **kwargs):
            type(self).calls += 1
            if type(self).calls == 1:
                raise AppError("ERP_ACTION_UNVERIFIED", "Selectors are unverified.", 409)
            return type("Result", (), {"status": "MANUAL_EXPORT_REQUIRED"})()

    monkeypatch.setattr(closure, "get_connector", lambda settings: FlakyConnector())
    monkeypatch.setattr(closure, "close_connector", lambda connector: None)

    investigation_id = _confirmed_investigation(client)
    client.post(
        f"/api/v1/investigations/{investigation_id}/closure-draft",
        headers={"X-Demo-User": "kidus"},
    )
    failed = client.post(
        f"/api/v1/closures/{investigation_id}/approve",
        headers={"X-Demo-User": "kidus"},
    )
    assert failed.status_code == 409
    draft = client.get(
        f"/api/v1/closures/{investigation_id}", headers={"X-Demo-User": "kidus"}
    ).json()
    assert draft["review_state"] == "draft"
    assert "POST_FAILED" in draft["submission_result"]

    retried = client.post(
        f"/api/v1/closures/{investigation_id}/approve",
        headers={"X-Demo-User": "kidus"},
    )
    assert retried.status_code == 200


def test_cross_user_closure_is_denied(client):
    investigation_id = _confirmed_investigation(client)
    client.post(
        f"/api/v1/investigations/{investigation_id}/closure-draft",
        headers={"X-Demo-User": "kidus"},
    )
    response = client.get(
        f"/api/v1/closures/{investigation_id}", headers={"X-Demo-User": "maya"}
    )
    assert response.status_code == 404
