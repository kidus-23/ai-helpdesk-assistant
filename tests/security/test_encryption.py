import pytest

from apps.api.app.db import SessionLocal, init_db
from apps.api.app.errors import AppError
from apps.api.app.models import Ticket
from services.security.crypto import decrypt_field, encrypt_field


def test_round_trip_and_randomness():
    first = encrypt_field("VPN disconnects after wake")
    second = encrypt_field("VPN disconnects after wake")
    assert first.startswith("enc:v1:")
    assert first != second
    assert decrypt_field(first) == "VPN disconnects after wake"


def test_tampered_ciphertext_is_rejected():
    value = encrypt_field("sensitive text")
    _, _, key_id, payload = value.split(":", 3)
    damaged = f"enc:v1:{key_id}:{payload[:-2]}AA"
    with pytest.raises(AppError) as exc:
        decrypt_field(damaged)
    assert exc.value.code == "FIELD_DECRYPTION_FAILED"


def test_legacy_plaintext_stays_readable():
    assert decrypt_field("plain legacy row") == "plain legacy row"


def test_missing_key_fails_closed(monkeypatch):
    monkeypatch.delenv("FIELD_ENCRYPTION_KEY", raising=False)
    monkeypatch.delenv("FIELD_ENCRYPTION_KEYS", raising=False)
    with pytest.raises(AppError) as exc:
        encrypt_field("secret")
    assert exc.value.code == "FIELD_ENCRYPTION_NOT_CONFIGURED"


def test_ticket_text_is_encrypted_at_rest_and_plaintext_in_api(client):
    init_db()
    with SessionLocal() as db:
        ticket = db.query(Ticket).filter(Ticket.source_ticket_id == "INC-1001").first()
        assert ticket.description.startswith("enc:v1:")

    response = client.get("/api/v1/tickets/1", headers={"X-Demo-User": "kidus"})
    assert response.status_code == 200
    body = response.json()
    assert "VPN client shows connected" in body["description"]
    assert "enc:v1" not in str(body)


def test_closure_sections_are_encrypted_at_rest(client):
    init_db()
    tickets = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"}).json()
    ticket_id = next(item["id"] for item in tickets if item["source_ticket_id"] == "INC-1001")
    investigation = client.post(
        "/api/v1/investigations",
        json={"ticket_id": ticket_id, "symptoms": "VPN drops after wake"},
        headers={"X-Demo-User": "kidus"},
    ).json()
    client.post(
        f"/api/v1/investigations/{investigation['id']}/steps",
        json={"planned_action": "Confirm fix with user", "confirm_success": True},
        headers={"X-Demo-User": "kidus"},
    )
    client.post(
        f"/api/v1/investigations/{investigation['id']}/closure-draft",
        headers={"X-Demo-User": "kidus"},
    ).json()

    from apps.api.app.models import ClosureDraft

    with SessionLocal() as db:
        row = (
            db.query(ClosureDraft)
            .filter(ClosureDraft.investigation_id == int(investigation["id"]))
            .first()
        )
        assert row.issue_identification_method.startswith("enc:v1:")
        assert row.problem_description.startswith("enc:v1:")
        assert row.solution_provided.startswith("enc:v1:")

    exported = client.get(
        f"/api/v1/closures/{investigation['id']}/export", headers={"X-Demo-User": "kidus"}
    )
    assert "enc:v1" not in exported.text
    assert "Issue Identification Method" in exported.text
