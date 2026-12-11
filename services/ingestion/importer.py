"""Legacy Excel/CSV import with quarantine, provenance, and idempotency."""

from __future__ import annotations

import csv
import hashlib
import io
import json
from datetime import datetime
from typing import Any

from sqlalchemy.orm import Session

from apps.api.app.db import utcnow
from apps.api.app.models import (
    ImportRowError,
    ImportRun,
    Ticket,
    TicketAccess,
    TicketEvent,
    User,
)
from contracts import ImportReport

from .normalize import PARSER_VERSION, map_columns, normalize_row
from services.security.crypto import encrypt_field

MAX_FILE_BYTES = 5 * 1024 * 1024
ALLOWED_EXTENSIONS = {".csv", ".tsv", ".xlsx", ".xls"}


def _decode(payload: bytes) -> str:
    for encoding in ("utf-8-sig", "utf-8", "latin-1"):
        try:
            return payload.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError("file encoding is not supported")


def parse_file(filename: str, payload: bytes) -> tuple[list[str], list[list[Any]]]:
    """Parse a supported export into header names and raw row values."""
    extension = "." + filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
    if extension not in ALLOWED_EXTENSIONS:
        raise ValueError(f"unsupported file type '{extension or 'none'}'")
    if len(payload) > MAX_FILE_BYTES:
        raise ValueError("file exceeds the 5 MB import limit")
    if not payload:
        raise ValueError("file is empty")

    if extension in {".csv", ".tsv"}:
        delimiter = "\t" if extension == ".tsv" else ","
        reader = csv.reader(io.StringIO(_decode(payload)), delimiter=delimiter)
        rows = [row for row in reader if any(str(cell).strip() for cell in row)]
    elif extension == ".xlsx":
        from openpyxl import load_workbook

        workbook = load_workbook(io.BytesIO(payload), read_only=True, data_only=True)
        sheet = workbook[workbook.sheetnames[0]]
        rows = [list(row) for row in sheet.iter_rows(values_only=True)]
        workbook.close()
        rows = [row for row in rows if any(cell not in (None, "") for cell in row)]
    else:
        import xlrd

        book = xlrd.open_workbook(file_contents=payload)
        sheet = book.sheet_by_index(0)
        rows = [sheet.row_values(index) for index in range(sheet.nrows)]
        rows = [row for row in rows if any(cell not in (None, "") for cell in row)]

    if len(rows) < 2:
        raise ValueError("file must contain a header row and at least one data row")
    return [str(cell).strip() for cell in rows[0]], rows[1:]


def _acl_grants(
    db: Session, mapped: dict[str, Any]
) -> list[tuple[str, str]] | None:
    """Return (principal, type) grants or None when scope cannot be verified."""
    subjects = {row[0] for row in db.query(User.subject).all()}
    teams = {
        team
        for row in db.query(User.teams).all()
        for team in (row[0] or [])
    }
    grants: list[tuple[str, str]] = []
    subject = mapped.get("assignment_subject")
    team = mapped.get("assignment_team")
    if subject and subject in subjects:
        grants.append((subject, "subject"))
    if team and team in teams:
        grants.append((team, "team"))
    return grants or None


def _report(run: ImportRun, *, idempotent: bool) -> ImportReport:
    counts = run.counts or {}
    return ImportReport(
        run_id=str(run.id),
        filename=run.filename,
        fingerprint=run.fingerprint,
        parser_version=run.parser_version,
        rows_seen=counts.get("rows_seen", 0),
        rows_imported=0 if idempotent else counts.get("rows_imported", 0),
        rows_updated=0 if idempotent else counts.get("rows_updated", 0),
        rows_skipped=counts.get("rows_seen", 0) if idempotent else counts.get("rows_skipped", 0),
        rows_quarantined=0 if idempotent else counts.get("rows_quarantined", 0),
        errors=list(run.errors or []),
    )


def import_export(
    db: Session,
    *,
    filename: str,
    payload: bytes,
    actor: str,
    aliases: dict[str, list[str]] | None = None,
) -> ImportReport:
    """Import a legacy export. Re-uploading the same bytes is a no-op."""
    # The aliases and parser version decide how bytes are interpreted, so a
    # changed mapping must be able to reprocess an earlier quarantined file.
    fingerprint = hashlib.sha256(
        json.dumps(
            {
                "payload": hashlib.sha256(payload).hexdigest(),
                "parser_version": PARSER_VERSION,
                "aliases": aliases or {},
            },
            sort_keys=True,
            ensure_ascii=False,
        ).encode("utf-8")
    ).hexdigest()
    existing = db.query(ImportRun).filter(ImportRun.fingerprint == fingerprint).first()
    if existing is not None:
        return _report(existing, idempotent=True)

    headers, rows = parse_file(filename, payload)
    mapping = map_columns(headers, aliases)

    run = ImportRun(
        filename=filename,
        fingerprint=fingerprint,
        parser_version=PARSER_VERSION,
        status="running",
        counts={},
        errors=[],
        actor=actor,
        created_at=utcnow(),
    )
    db.add(run)
    db.flush()

    counts = {
        "rows_seen": len(rows),
        "rows_imported": 0,
        "rows_updated": 0,
        "rows_skipped": 0,
        "rows_quarantined": 0,
    }
    errors: list[str] = []

    for offset, raw_row in enumerate(rows, start=2):
        mapped, row_errors, unmapped = normalize_row(list(raw_row), mapping, offset)
        grants = _acl_grants(db, mapped) if not row_errors else None
        if grants is None and not row_errors:
            row_errors.append(
                f"row {offset}: no resolvable subject or team grant; scope must be verified"
            )
        if row_errors:
            counts["rows_quarantined"] += 1
            errors.extend(row_errors)
            db.add(
                ImportRowError(
                    import_run_id=run.id,
                    row_number=offset,
                    errors=row_errors,
                    raw_fields={"values": [str(value) for value in raw_row], "unmapped": unmapped},
                )
            )
            continue

        current = (
            db.query(Ticket)
            .filter(
                Ticket.source_system == "legacy_export",
                Ticket.source_ticket_id == mapped["source_ticket_id"],
            )
            .first()
        )
        if current is not None and current.content_hash == mapped["content_hash"]:
            counts["rows_skipped"] += 1
            continue

        source_updated_at = mapped.get("updated_at") or mapped.get("created_at") or utcnow()
        if isinstance(source_updated_at, datetime) and source_updated_at.tzinfo:
            source_updated_at = source_updated_at.replace(tzinfo=None)

        resolution = mapped.get("resolution", "")
        shared = dict(
            title=mapped["title"],
            description=encrypt_field(mapped.get("description", "")),
            status=mapped.get("status", "assigned"),
            priority=mapped.get("priority", "normal"),
            assignment_subject=mapped.get("assignment_subject"),
            assignment_team=mapped.get("assignment_team"),
            source_updated_at=source_updated_at,
            cached_at=utcnow(),
            raw_fields={"_unmapped": unmapped, "source_file": filename},
            sensitivity="sensitive",
            content_hash=mapped["content_hash"],
            import_run_id=str(run.id),
            parser_version=PARSER_VERSION,
            source_reference=f"legacy:{filename}:row {offset}",
        )

        if current is None:
            ticket = Ticket(
                source_system="legacy_export",
                source_ticket_id=mapped["source_ticket_id"],
                version=1,
                source_type="legacy_export",
                **shared,
            )
            db.add(ticket)
            db.flush()
            for principal, access_type in grants:
                db.add(
                    TicketAccess(
                        ticket_id=ticket.id,
                        principal=principal,
                        access_type=access_type,
                        provenance=f"legacy-import:{run.id}",
                    )
                )
            counts["rows_imported"] += 1
            ticket_id = ticket.id
        else:
            for field, value in shared.items():
                setattr(current, field, value)
            current.version = (current.version or 1) + 1
            # Assignment is mutable, so the grants derived from it must be too.
            # Replace only grants this importer owns; externally managed grants
            # are left untouched.
            db.query(TicketAccess).filter(
                TicketAccess.ticket_id == current.id,
                TicketAccess.provenance.like("legacy-import:%"),
            ).delete(synchronize_session=False)
            for principal, access_type in grants:
                db.add(
                    TicketAccess(
                        ticket_id=current.id,
                        principal=principal,
                        access_type=access_type,
                        provenance=f"legacy-import:{run.id}",
                    )
                )
            counts["rows_updated"] += 1
            ticket_id = current.id

        if resolution:
            db.add(
                TicketEvent(
                    ticket_id=ticket_id,
                    event_type="resolution",
                    actor=mapped.get("assignment_subject") or "legacy_export",
                    text=encrypt_field(resolution),
                    occurred_at=source_updated_at,
                    outcome=mapped.get("outcome", "neutral"),
                    payload={"import_run_id": str(run.id)},
                )
            )

    run.counts = counts
    run.errors = errors
    run.status = "completed"
    db.commit()
    return _report(run, idempotent=False)
