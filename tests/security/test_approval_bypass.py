import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta

from apps.api.app.db import SessionLocal, utcnow
from apps.api.app.errors import AppError
from apps.api.app.models import ActionApproval
from contracts import Principal
from services.investigation import orchestrator
from services.investigation.orchestrator import decide_approval
from services.investigation.tools import execute_tool


def _ticket_id(client, source_id="INC-1001"):
    tickets = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"}).json()
    return next(item["id"] for item in tickets if item["source_ticket_id"] == source_id)


def _start(client):
    return client.post(
        "/api/v1/investigations",
        json={
            "ticket_id": _ticket_id(client),
            "symptoms": "VPN disconnects after laptop wake with VPN-4042",
            "environment": "Windows 11, HQ",
        },
        headers={"X-Demo-User": "kidus"},
    ).json()


def test_modifying_tool_cannot_run_without_approval_record():
    try:
        execute_tool("ticket.update_field", {"field": "status"}, approved=True, approver=None)
        raise AssertionError("expected AppError")
    except AppError as exc:
        assert exc.code == "APPROVAL_REQUIRED"


def test_modifying_step_waits_for_approval_and_does_not_execute(client):
    investigation = _start(client)
    response = client.post(
        f"/api/v1/investigations/{investigation['id']}/steps",
        json={
            "planned_action": "Change ticket status to resolved",
            "risk_class": "modifying",
            "parameters": {"field": "status", "value": "resolved"},
        },
        headers={"X-Demo-User": "kidus"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["state"] == "AwaitingApproval"
    assert body["steps"][-1]["approval_required"] is True
    assert body["steps"][-1]["outcome"] is None

    approvals = client.get(
        f"/api/v1/investigations/{investigation['id']}/approvals",
        headers={"X-Demo-User": "kidus"},
    ).json()
    assert len(approvals) == 1
    assert approvals[0]["decision"] == "pending"


def test_approval_then_execution_records_approver(client):
    investigation = _start(client)
    client.post(
        f"/api/v1/investigations/{investigation['id']}/steps",
        json={
            "planned_action": "Set priority to high",
            "risk_class": "modifying",
            "parameters": {"field": "priority", "value": "high"},
        },
        headers={"X-Demo-User": "kidus"},
    )
    approval_id = client.get(
        f"/api/v1/investigations/{investigation['id']}/approvals",
        headers={"X-Demo-User": "kidus"},
    ).json()[0]["id"]

    approved = client.post(
        f"/api/v1/actions/{approval_id}/approval",
        json={"decision": "approved"},
        headers={"X-Demo-User": "kidus"},
    )
    assert approved.status_code == 200
    assert approved.json()["steps"][-1]["outcome"] == "approved change recorded"
    decision = client.get(
        f"/api/v1/investigations/{investigation['id']}/approvals",
        headers={"X-Demo-User": "kidus"},
    ).json()[0]
    assert decision["decision"] == "approved"
    assert decision["approver"] == "kidus"


def test_expired_approval_cannot_execute_action(client):
    investigation = _start(client)
    client.post(
        f"/api/v1/investigations/{investigation['id']}/steps",
        json={
            "planned_action": "Set priority to high",
            "risk_class": "modifying",
            "parameters": {"field": "priority", "value": "high"},
        },
        headers={"X-Demo-User": "kidus"},
    )
    approval_id = client.get(
        f"/api/v1/investigations/{investigation['id']}/approvals",
        headers={"X-Demo-User": "kidus"},
    ).json()[0]["id"]
    with SessionLocal() as db:
        approval = db.query(ActionApproval).filter(ActionApproval.id == approval_id).first()
        approval.expires_at = utcnow() - timedelta(minutes=1)
        db.commit()

    expired = client.post(
        f"/api/v1/actions/{approval_id}/approval",
        json={"decision": "approved"},
        headers={"X-Demo-User": "kidus"},
    )
    assert expired.status_code == 409
    assert expired.json()["code"] == "APPROVAL_EXPIRED"

    recorded = client.get(
        f"/api/v1/investigations/{investigation['id']}/approvals",
        headers={"X-Demo-User": "kidus"},
    ).json()[0]
    assert recorded["decision"] == "denied"
    assert recorded["approver"] == "system"
    current = client.get(
        f"/api/v1/investigations/{investigation['id']}",
        headers={"X-Demo-User": "kidus"},
    )
    assert current.json()["state"] == "AwaitingEmployee"


def test_concurrent_decisions_execute_action_once(client, monkeypatch):
    investigation = _start(client)
    client.post(
        f"/api/v1/investigations/{investigation['id']}/steps",
        json={
            "planned_action": "Set priority to high",
            "risk_class": "modifying",
            "parameters": {"field": "priority", "value": "high"},
        },
        headers={"X-Demo-User": "kidus"},
    )
    approval_id = client.get(
        f"/api/v1/investigations/{investigation['id']}/approvals",
        headers={"X-Demo-User": "kidus"},
    ).json()[0]["id"]

    calls: list[int] = []
    lock = threading.Lock()
    real_execute = orchestrator.execute_tool

    def counted_execute(*args, **kwargs):
        with lock:
            calls.append(1)
        return real_execute(*args, **kwargs)

    monkeypatch.setattr(orchestrator, "execute_tool", counted_execute)
    principal = Principal(
        subject="kidus", display_name="Kidus", roles=["employee"], teams=["it-support"]
    )
    barrier = threading.Barrier(4)

    def attempt(_: int) -> str:
        with SessionLocal() as db:
            barrier.wait()
            try:
                decide_approval(
                    db, user=principal, approval_id=approval_id, decision="approved"
                )
                return "ok"
            except AppError as exc:
                return exc.code

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(attempt, range(4)))

    assert outcomes.count("ok") == 1
    assert outcomes.count("APPROVAL_ALREADY_DECIDED") == 3
    assert len(calls) == 1


def test_denied_approval_skips_action(client):
    investigation = _start(client)
    client.post(
        f"/api/v1/investigations/{investigation['id']}/steps",
        json={"planned_action": "Set priority to high", "risk_class": "modifying"},
        headers={"X-Demo-User": "kidus"},
    )
    approval_id = client.get(
        f"/api/v1/investigations/{investigation['id']}/approvals",
        headers={"X-Demo-User": "kidus"},
    ).json()[0]["id"]
    denied = client.post(
        f"/api/v1/actions/{approval_id}/approval",
        json={"decision": "denied"},
        headers={"X-Demo-User": "kidus"},
    )
    assert denied.status_code == 200
    last_step = denied.json()["steps"][-1]
    assert last_step["status"] == "skipped"
    assert "denied by kidus" in last_step["error"]

    recorded = client.get(
        f"/api/v1/investigations/{investigation['id']}/approvals",
        headers={"X-Demo-User": "kidus"},
    ).json()[0]
    assert recorded["decision"] == "denied"
    assert recorded["approver"] == "kidus"
