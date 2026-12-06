from datetime import datetime, timezone

import pytest

from apps.api.app.errors import AppError
from services.connectors.base import ActionApprovalContext, ApprovedClosure
from services.connectors.edge import EdgeSessionConnector
from services.connectors.profile import load_profile

APPROVAL = ActionApprovalContext(
    approver="kidus",
    decision="approved",
    approved_at=datetime.now(timezone.utc),
    scope="closure:1",
    source="closure_review",
)
CLOSURE = ApprovedClosure(
    source_id="INC-1",
    issue_identification_method="Matched to recorded case",
    problem_description="VPN drops after wake",
    solution_provided="Disabled adapter power saving",
)


def _profile():
    profile = load_profile(
        "config/erp_profiles/mmcytech.example.json"
    )
    profile.verified = True
    profile.capabilities.submit_closure = True
    action = profile.actions.post_closure
    action.enabled = True
    action.verified = True
    action.open_compose = "#new-entry"
    action.source_id_field = "#ticket-id"
    action.issue_field = "#issue"
    action.problem_field = "#problem"
    action.solution_field = "#solution"
    action.submit_button = "#post"
    return profile


def test_posting_without_approval_record_is_denied():
    connector = EdgeSessionConnector(_profile())
    with pytest.raises(AppError) as exc:
        connector.submit_closure("INC-1", CLOSURE)
    assert exc.value.code == "APPROVAL_REQUIRED"


def test_disabled_posting_falls_back_to_manual_export():
    profile = load_profile("config/erp_profiles/mmcytech.example.json")
    connector = EdgeSessionConnector(profile)
    result = connector.submit_closure("INC-1", CLOSURE, APPROVAL)
    assert result.status == "MANUAL_EXPORT_REQUIRED"


def test_verified_posting_runs_in_employee_session_and_records_approver(monkeypatch):
    events = []

    class FakeHandle:
        def __init__(self, selector):
            self.selector = selector

        def click(self):
            events.append(("click", self.selector))

        def fill(self, value):
            events.append(("fill", self.selector, value))

    class FakeLocator:
        def __init__(self, selector):
            self.first = FakeHandle(selector)

    class FakePage:
        def locator(self, selector):
            return FakeLocator(selector)

    connector = EdgeSessionConnector(_profile())
    monkeypatch.setattr(connector, "_signed_in_page", lambda: FakePage())
    result = connector.submit_closure("INC-1", CLOSURE, APPROVAL)

    assert result.status == "SUBMITTED"
    assert "Posted as kidus" in result.detail
    assert ("click", "#new-entry") in events
    assert ("fill", "#solution", "Disabled adapter power saving") in events
    assert ("click", "#post") in events


def test_closure_approve_passes_employee_approval_context(client, monkeypatch):
    from services.investigation import closure as closure_module

    captured = {}

    class FakeConnector:
        def submit_closure(self, source_id, closure, approval):
            captured["approval"] = approval
            from services.connectors.base import SubmissionResult

            return SubmissionResult(
                status="SUBMITTED", detail="Posted as kidus in the Edge session"
            )

    monkeypatch.setattr(closure_module, "get_connector", lambda settings: FakeConnector())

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
    )
    approved = client.post(
        f"/api/v1/closures/{investigation['id']}/approve",
        headers={"X-Demo-User": "kidus"},
    )
    assert approved.status_code == 200
    assert captured["approval"].approver == "kidus"
    assert captured["approval"].decision == "approved"
    assert captured["approval"].source == "closure_review"
