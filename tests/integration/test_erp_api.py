def test_status_reports_mock_connector_by_default(client):
    response = client.get("/api/v1/erp/status", headers={"X-Demo-User": "admin"})
    assert response.status_code == 200
    assert response.json()["state"] == "mock"


def test_employee_cannot_view_erp_profile(client):
    response = client.get("/api/v1/erp/profile", headers={"X-Demo-User": "kidus"})
    assert response.status_code == 403


def test_admin_sees_unverified_profile_without_secrets(client):
    response = client.get("/api/v1/erp/profile", headers={"X-Demo-User": "admin"})
    assert response.status_code == 200
    profile = response.json()
    assert profile["organization"] == "MMCY Technology"
    assert profile["verified"] is False
    assert profile["selectors"]["ticket_row"] == ""
    assert "cookie" not in str(profile).lower()


def test_discovery_fails_closed_without_edge_session(client):
    response = client.post("/api/v1/erp/discover", headers={"X-Demo-User": "admin"})
    assert response.status_code == 409
    assert response.json()["code"] == "ERP_DISCOVERY_LOCAL_ONLY"
