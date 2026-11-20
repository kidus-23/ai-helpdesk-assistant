def test_search_returns_ranked_evidence_with_features(client):
    response = client.get(
        "/api/v1/search", params={"q": "VPN-4042 reconnect"}, headers={"X-Demo-User": "kidus"}
    )
    assert response.status_code == 200
    body = response.json()
    assert body["evidence"]
    first = body["evidence"][0]
    assert first["entity_type"] == "ticket"
    assert first["provenance"]["source_ticket_id"]
    assert first["citation_offset"] >= 0
    assert first["rationale"].startswith("Ranked features")
    assert "score" in first["features"]


def test_search_filters_by_authorization(client):
    response = client.get(
        "/api/v1/search", params={"q": "VPN-4042"}, headers={"X-Demo-User": "maya"}
    )
    ids = {item["provenance"]["source_ticket_id"] for item in response.json()["evidence"]}
    assert "INC-1001" not in ids


def test_insufficient_evidence_is_explained_not_fabricated(client):
    response = client.get(
        "/api/v1/search", params={"q": "zzzznonexistentterm"}, headers={"X-Demo-User": "kidus"}
    )
    body = response.json()
    assert body["evidence"] == []
    assert "not be padded" in body["sufficiency_note"]


def test_short_query_is_rejected(client):
    response = client.get(
        "/api/v1/search", params={"q": "a"}, headers={"X-Demo-User": "kidus"}
    )
    assert response.status_code == 422
    assert response.json()["code"] == "VALIDATION_ERROR"
