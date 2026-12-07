from datetime import datetime, timezone

import pytest

from apps.api.app.config import Settings
from apps.api.app.errors import AppError
from services.connectors import edge_bridge as bridge_module
from services.connectors.base import ActionApprovalContext, ApprovedClosure
from services.connectors.edge_bridge import EdgeBridgeConnector
from services.connectors.profile import load_profile
from services.connectors.registry import get_connector

PROFILE = load_profile("config/erp_profiles/mmcytech.example.json")
APPROVAL = ActionApprovalContext(
    approver="kidus",
    decision="approved",
    approved_at=datetime.now(timezone.utc),
    scope="closure:1",
    source="closure_review",
)
CLOSURE = ApprovedClosure(
    source_id="INC-1",
    issue_identification_method="a",
    problem_description="b",
    solution_provided="c",
)


class FakeResponse:
    def __init__(self, status=200, body=None):
        self.status_code = status
        self._body = body or {}

    def json(self):
        return self._body


def _fake_client(monkeypatch, response):
    captured = {}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            return None

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def request(self, method, url, headers, **kwargs):
            captured.update(method=method, url=url, headers=headers, kwargs=kwargs)
            return response

    monkeypatch.setattr(bridge_module.httpx, "Client", FakeClient)
    return captured


def test_bridge_sends_token_and_parses_tickets(monkeypatch):
    response = FakeResponse(
        body={
            "items": [
                {
                    "source_id": "INC-1",
                    "title": "VPN issue",
                    "description": "dns",
                    "status": "assigned",
                    "priority": "high",
                    "assignment_subject": "kidus",
                    "assignment_team": "it-support",
                    "source_updated_at": "2026-12-07T09:00:00",
                    "raw_fields": {},
                    "events": [],
                    "version": 1,
                    "sensitivity": "sensitive",
                    "ACL": ["kidus"],
                }
            ],
            "next_cursor": None,
        }
    )
    captured = _fake_client(monkeypatch, response)
    connector = EdgeBridgeConnector(PROFILE, "https://tunnel.example.org/", "secret-token")

    page = connector.list_tickets({"subject": "kidus", "teams": ["it-support"]})

    assert captured["headers"] == {"X-Bridge-Token": "secret-token"}
    assert captured["url"] == "https://tunnel.example.org/tickets"
    assert page.items[0].source_id == "INC-1"
    assert page.items[0].ACL == ("kidus",)


def test_bridge_authentication_required_uses_edge_instructions(monkeypatch):
    _fake_client(monkeypatch, FakeResponse(status=401))
    connector = EdgeBridgeConnector(PROFILE, "https://tunnel.example.org", "token")
    with pytest.raises(AppError) as exc:
        connector.list_tickets({})
    assert exc.value.code == "AUTHENTICATION_REQUIRED"
    assert "Microsoft Edge" in exc.value.message


def test_bridge_post_requires_approval(monkeypatch):
    _fake_client(monkeypatch, FakeResponse())
    connector = EdgeBridgeConnector(PROFILE, "https://tunnel.example.org", "token")
    with pytest.raises(AppError) as exc:
        connector.submit_closure("INC-1", CLOSURE)
    assert exc.value.code == "APPROVAL_REQUIRED"


def test_bridge_post_sends_approval_context(monkeypatch):
    captured = _fake_client(
        monkeypatch,
        FakeResponse(body={"status": "SUBMITTED", "detail": "Posted as kidus"}),
    )
    connector = EdgeBridgeConnector(PROFILE, "https://tunnel.example.org", "token")
    result = connector.submit_closure("INC-1", CLOSURE, APPROVAL)
    assert result.status == "SUBMITTED"
    assert captured["method"] == "POST"
    assert captured["kwargs"]["json"]["approval"]["approver"] == "kidus"


def test_registry_selects_bridge_connector():
    settings = Settings(
        erp_connector="edge_bridge",
        edge_bridge_url="https://tunnel.example.org",
        edge_bridge_token="token",
    )
    connector = get_connector(settings)
    assert isinstance(connector, EdgeBridgeConnector)
