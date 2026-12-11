from datetime import datetime

from apps.api.app.db import SessionLocal, init_db
from apps.api.app.models import ImportRowError, Ticket
from services.ingestion.importer import import_export, parse_file
from services.ingestion.normalize import (
    content_hash,
    map_columns,
    normalize_row,
    parse_date,
)

CSV = (
    b"Ticket ID,Subject,Description,Status,Priority,Assigned To,Team,Updated,Solution,Outcome,Legacy Notes\n"
    b"LEG-9001,VPN DNS failure,DNS fails on VPN,resolved,high,kidus,it-support,2026-09-12 09:00,Added DNS suffix,success,extra-1\n"
    b"LEG-9002,No owner,Unassigned item,assigned,medium,,,2026-09-01 08:00,,neutral,extra-2\n"
)


def test_map_columns_recognizes_legacy_headers():
    mapping = map_columns(["Ticket ID", "Subject", "Assigned To", "Updated", "Mystery"])
    assert mapping == {0: "source_ticket_id", 1: "title", 2: "assignment_subject", 3: "updated_at"}


def test_parse_date_supports_common_export_formats():
    assert parse_date("2026-09-12 09:00") == datetime(2026, 9, 12, 9, 0)
    assert parse_date("09/12/2026") == datetime(2026, 9, 12)
    assert parse_date("not a date") is None
    assert parse_date("2026-01-01T10:00:00+05:00") == datetime(2026, 1, 1, 5, 0)
    assert parse_date("2026-01-01T10:00:00Z") == datetime(2026, 1, 1, 10, 0)


def test_normalize_row_quarantines_missing_required_field():
    mapping = map_columns(["Ticket ID", "Subject", "Updated"])
    mapped, errors, _ = normalize_row(["", "A title", "2026-09-12"], mapping, 4)
    assert any("source_ticket_id" in error for error in errors)
    assert "content_hash" not in mapped


def test_content_hash_is_stable_for_identical_rows():
    mapping = map_columns(["Ticket ID", "Subject", "Updated"])
    first, _, _ = normalize_row(["LEG-1", "A title", "2026-09-12"], mapping, 2)
    second, _, _ = normalize_row(["LEG-1", "A title", "2026-09-12"], mapping, 3)
    assert content_hash(first) == content_hash(second)


def test_parse_file_rejects_unsupported_type():
    try:
        parse_file("export.pdf", CSV)
        raise AssertionError("expected ValueError")
    except ValueError as exc:
        assert "unsupported file type" in str(exc)


def test_changed_aliases_can_reprocess_a_quarantined_file():
    payload = b"Reference,Subject,Assigned To,Updated\nIMP-1,A title,kidus,2026-09-12\n"
    init_db()
    with SessionLocal() as db:
        first = import_export(db, filename="custom.csv", payload=payload, actor="admin")
        assert first.rows_quarantined == 1
        assert first.rows_imported == 0

        second = import_export(
            db,
            filename="custom.csv",
            payload=payload,
            actor="admin",
            aliases={"source_ticket_id": ["reference"]},
        )
        assert second.rows_imported == 1
        assert second.rows_quarantined == 0


def test_reassignment_replaces_stale_import_grants():
    reassigned = CSV.replace(b"DNS fails on VPN", b"DNS fails on VPN again").replace(
        b",kidus,it-support,", b",maya,it-support,"
    )
    init_db()
    with SessionLocal() as db:
        import_export(db, filename="first.csv", payload=CSV, actor="admin")
        report = import_export(db, filename="second.csv", payload=reassigned, actor="admin")
        assert report.rows_updated == 1

        ticket = (
            db.query(Ticket)
            .filter(Ticket.source_ticket_id == "LEG-9001")
            .first()
        )
        grants = {grant.principal for grant in ticket.access_entries}
        assert grants == {"maya", "it-support"}
        assert "kidus" not in grants


def test_import_is_idempotent_and_quarantines_unknown_acl():
    init_db()
    with SessionLocal() as db:
        first = import_export(db, filename="export.csv", payload=CSV, actor="admin")
        assert first.rows_imported == 1
        assert first.rows_quarantined == 1
        assert db.query(ImportRowError).count() == 1

        ticket = (
            db.query(Ticket)
            .filter(Ticket.source_ticket_id == "LEG-9001")
            .first()
        )
        assert ticket.source_type == "legacy_export"
        assert ticket.raw_fields["_unmapped"]["column_11"] == "extra-1"
        assert {grant.principal for grant in ticket.access_entries} == {
            "kidus",
            "it-support",
        }

        second = import_export(db, filename="export.csv", payload=CSV, actor="admin")
        assert second.rows_imported == 0
        assert second.rows_skipped == 2
        assert db.query(Ticket).filter(Ticket.source_ticket_id == "LEG-9001").count() == 1
