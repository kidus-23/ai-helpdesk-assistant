import pytest
from fastapi import HTTPException

from apps.api.app.auth import get_current_user
from apps.api.app.config import Settings, get_settings
from apps.api.app.main import app
from services.connectors.mock import MockERPConnector


def test_me_returns_employee_permissions(client):
    response = client.get("/api/v1/me", headers={"X-Demo-User": "kidus"})
    assert response.status_code == 200
    body = response.json()
    assert body["principal"]["subject"] == "kidus"
    assert "ticket:read" in body["policy"]["permissions"]
    assert "import:write" not in body["policy"]["permissions"]
    assert body["connector"]["capabilities"]["submit_closure"] is False


def test_me_returns_admin_permissions(client):
    response = client.get("/api/v1/me", headers={"X-Demo-User": "admin"})
    assert response.status_code == 200
    assert "import:write" in response.json()["policy"]["permissions"]


def test_unknown_identity_rejected(client):
    response = client.get("/api/v1/me", headers={"X-Demo-User": "stranger"})
    assert response.status_code == 401
    assert response.json()["code"] == "UNKNOWN_PRINCIPAL"


def test_demo_header_requires_explicit_opt_in(client):
    app.dependency_overrides[get_settings] = lambda: Settings(demo_mode=False)
    try:
        response = client.get("/api/v1/me", headers={"X-Demo-User": "admin"})
    finally:
        app.dependency_overrides.clear()
    assert response.status_code == 401
    assert response.json()["code"] == "AUTH_REQUIRED"


def test_demo_header_ignored_when_auth_is_configured(client):
    for settings in (
        Settings(demo_mode=True, auth_enabled=True),
        Settings(demo_mode=True, app_env="production"),
    ):
        app.dependency_overrides[get_settings] = lambda s=settings: s
        try:
            response = client.get("/api/v1/me", headers={"X-Demo-User": "admin"})
        finally:
            app.dependency_overrides.clear()
        assert response.status_code == 401
        assert response.json()["code"] == "AUTH_REQUIRED"


def test_development_identity_disabled_in_production(request_stub):
    with pytest.raises(HTTPException) as exc:
        get_current_user(
            request=request_stub,
            x_demo_user="kidus",
            settings=Settings(app_env="production", demo_mode=False),
        )
    assert exc.value.status_code == 401


def test_mock_connector_declares_read_but_not_modify():
    connector = MockERPConnector()
    assert connector.health().healthy is True
    assert connector.capabilities().read_tickets is True
    assert connector.capabilities().submit_closure is False
    assert connector.submit_closure("INC-1001", object()).status == "MANUAL_EXPORT_REQUIRED"
