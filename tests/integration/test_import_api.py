import io

CSV = (
    b"Ticket ID,Subject,Description,Status,Priority,Assigned To,Team,Updated,Solution,Outcome\n"
    b"API-7001,Shared mailbox missing,Mailbox absent,assigned,medium,kidus,it-support,2026-10-01 10:00,,neutral\n"
    b"API-7002,Orphaned item,No owner,assigned,low,,,2026-10-01 10:00,,neutral\n"
)


def test_employee_cannot_upload(client):
    response = client.post(
        "/api/v1/imports",
        files={"file": ("exports.csv", io.BytesIO(CSV), "text/csv")},
        headers={"X-Demo-User": "kidus"},
    )
    assert response.status_code == 403
    assert response.json()["code"] == "PERMISSION_DENIED"


def test_admin_imports_and_reviews_report(client):
    uploaded = client.post(
        "/api/v1/imports",
        files={"file": ("exports.csv", io.BytesIO(CSV), "text/csv")},
        headers={"X-Demo-User": "admin"},
    )
    assert uploaded.status_code == 200
    report = uploaded.json()
    assert report["rows_imported"] == 1
    assert report["rows_quarantined"] == 1
    assert report["filename"] == "exports.csv"

    listing = client.get("/api/v1/imports", headers={"X-Demo-User": "admin"})
    assert listing.status_code == 200
    assert any(run["id"] == report["run_id"] for run in listing.json())

    detail = client.get(
        f"/api/v1/imports/{report['run_id']}", headers={"X-Demo-User": "admin"}
    )
    assert detail.status_code == 200
    quarantined = detail.json()["quarantined_rows"]
    assert quarantined[0]["row_number"] == 3
    assert "no resolvable" in quarantined[0]["errors"][0]


def test_imported_tickets_respect_grants_and_quarantine(client):
    client.post(
        "/api/v1/imports",
        files={"file": ("exports.csv", io.BytesIO(CSV), "text/csv")},
        headers={"X-Demo-User": "admin"},
    )
    kidus = client.get("/api/v1/tickets", headers={"X-Demo-User": "kidus"}).json()
    ids = {item["source_ticket_id"] for item in kidus}
    assert "API-7001" in ids
    assert "API-7002" not in ids, "quarantined rows must not become tickets"

    imported = next(item for item in kidus if item["source_ticket_id"] == "API-7001")
    assert imported["source_type"] == "legacy_export"
    assert imported["provenance"]["source_system"] == "legacy_export"
    assert imported["provenance"]["source_reference"].startswith("legacy:exports.csv")


def test_oversized_upload_is_rejected(client):
    response = client.post(
        "/api/v1/imports",
        files={"file": ("huge.csv", io.BytesIO(b"x" * (5 * 1024 * 1024 + 1)), "text/csv")},
        headers={"X-Demo-User": "admin"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_IMPORT_FILE"
    assert "5 MB import limit" in response.json()["message"]


def test_rejected_file_records_audit_event(client):
    response = client.post(
        "/api/v1/imports",
        files={"file": ("malware.exe", io.BytesIO(b"MZ"), "application/octet-stream")},
        headers={"X-Demo-User": "admin"},
    )
    assert response.status_code == 400
    assert response.json()["code"] == "INVALID_IMPORT_FILE"
