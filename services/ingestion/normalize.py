"""Field mapping, normalization, and row-level validation for legacy exports."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from typing import Any

PARSER_VERSION = "legacy-import-v1"

ALIASES: dict[str, tuple[str, ...]] = {
    "source_ticket_id": ("ticket id", "ticket_id", "incident", "incident id", "case id", "id"),
    "title": ("title", "subject", "summary"),
    "description": ("description", "details", "notes", "problem"),
    "status": ("status", "state"),
    "priority": ("priority", "severity"),
    "assignment_subject": ("assigned to", "assigned_to", "assignee", "owner", "assigned"),
    "assignment_team": ("team", "group", "queue"),
    "created_at": ("created", "created at", "opened", "created_at"),
    "updated_at": ("updated", "updated at", "last modified", "updated_at"),
    "resolution": ("resolution", "solution", "fix", "resolved by"),
    "outcome": ("outcome", "result", "success"),
}

REQUIRED = ("source_ticket_id", "title")

_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%Y-%m-%d",
    "%m/%d/%Y %H:%M",
    "%m/%d/%Y",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y",
)


def _key(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.strip().lower()).strip()


def map_columns(
    headers: list[str], aliases: dict[str, list[str]] | None = None
) -> dict[int, str]:
    """Map column positions to logical fields, keeping unknown columns raw."""
    combined = dict(ALIASES)
    if aliases:
        combined.update(
            {field: tuple(str(item) for item in values) for field, values in aliases.items()}
        )
    mapping: dict[int, str] = {}
    for index, header in enumerate(headers):
        normalized = _key(header)
        for field, aliases_for_field in combined.items():
            if normalized in aliases_for_field:
                mapping[index] = field
                break
    return mapping


def _naive_utc(value: datetime) -> datetime:
    """Store a single UTC clock time; naive values are already assumed UTC."""
    if value.tzinfo is not None:
        value = value.astimezone(timezone.utc)
    return value.replace(tzinfo=None)


def parse_date(value: Any) -> datetime | None:
    if value is None or str(value).strip() == "":
        return None
    if isinstance(value, datetime):
        return _naive_utc(value)
    text = str(value).strip()
    try:
        return _naive_utc(datetime.fromisoformat(text.replace("Z", "+00:00")))
    except ValueError:
        pass
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            continue
    return None


def _clean(value: Any) -> str:
    if value is None:
        return ""
    return re.sub(r"[ \t]+", " ", str(value)).strip()


def content_hash(mapped: dict[str, Any]) -> str:
    canonical = {
        field: mapped.get(field)
        for field in (
            "source_ticket_id",
            "title",
            "description",
            "status",
            "priority",
            "assignment_subject",
            "assignment_team",
            "resolution",
        )
    }
    canonical["updated_at"] = (
        mapped["updated_at"].isoformat() if mapped.get("updated_at") else None
    )
    payload = json.dumps(canonical, sort_keys=True, ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def normalize_row(
    values: list[Any], mapping: dict[int, str], row_number: int
) -> tuple[dict[str, Any], list[str], dict[str, Any]]:
    """Return (mapped fields, errors, unmapped source fields)."""
    mapped: dict[str, Any] = {}
    unmapped: dict[str, Any] = {}
    errors: list[str] = []

    for index, value in enumerate(values):
        field = mapping.get(index)
        text = _clean(value)
        if field is None:
            if text:
                unmapped[f"column_{index + 1}"] = text
            continue
        if field in {"created_at", "updated_at"}:
            parsed = parse_date(value)
            if parsed is None and text:
                errors.append(f"row {row_number}: '{field}' is not a supported date")
            mapped[field] = parsed
        else:
            mapped[field] = text

    for field in REQUIRED:
        if not mapped.get(field):
            errors.append(f"row {row_number}: missing required field '{field}'")

    if mapped.get("assignment_subject"):
        mapped["assignment_subject"] = mapped["assignment_subject"].lower()
    if mapped.get("assignment_team"):
        mapped["assignment_team"] = mapped["assignment_team"].lower()
    if mapped.get("status"):
        mapped["status"] = mapped["status"].lower()
    if mapped.get("priority"):
        mapped["priority"] = mapped["priority"].lower()

    outcome = mapped.get("outcome", "").lower()
    if outcome in {"success", "true", "yes", "resolved", "1"}:
        mapped["outcome"] = "success"
    elif outcome in {"failure", "false", "no", "failed", "0"}:
        mapped["outcome"] = "failure"
    else:
        mapped["outcome"] = "neutral"

    if not errors:
        mapped["content_hash"] = content_hash(mapped)
        mapped["unmapped"] = unmapped
    return mapped, errors, unmapped
