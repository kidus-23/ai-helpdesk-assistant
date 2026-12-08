"""Organization-editable ERP profile.

A profile contains only public configuration: URLs, DOM selectors, and field
names. It never contains credentials, cookies, tokens, or MFA material. A
profile is unusable by the read connector until a human verifies its selectors
against a live signed-in session.
"""

from __future__ import annotations

import json
from pathlib import Path

from pydantic import BaseModel, Field

from apps.api.app.errors import AppError

from .base import SourceTicket

SOURCE_FIELDS = set(SourceTicket.__dataclass_fields__)

DEFAULT_AUTH_INSTRUCTIONS = (
    "Open Microsoft Edge, navigate to the ERP helpdesk, sign in normally, "
    "then return to the assistant and retry. The assistant never signs in for you."
)


class Selectors(BaseModel):
    ticket_row: str = ""
    ticket_id: str = ""
    title: str = ""
    status: str = ""
    priority: str = ""
    assignee: str = ""
    team: str = ""
    updated_at: str = ""
    detail_link: str = ""
    description: str = ""
    event_item: str = ""


class FieldMap(BaseModel):
    ticket_id: str = "source_id"
    title: str = "title"
    status: str = "status"
    priority: str = "priority"
    assignee: str = "assignment_subject"
    team: str = "assignment_team"
    updated_at: str = "source_updated_at"
    description: str = "description"


class Capabilities(BaseModel):
    read_tickets: bool = False
    list_changes: bool = False
    submit_closure: bool = False


class PostClosureAction(BaseModel):
    enabled: bool = False
    verified: bool = False
    open_compose: str = ""
    source_id_field: str = ""
    issue_field: str = ""
    problem_field: str = ""
    solution_field: str = ""
    submit_button: str = ""


class Actions(BaseModel):
    post_closure: PostClosureAction = Field(default_factory=PostClosureAction)


class ERPProfile(BaseModel):
    organization: str
    base_url: str
    login_url: str | None = None
    session_mode: str = "edge_cdp"
    detail_url_template: str = ""
    auth_instructions: str = DEFAULT_AUTH_INSTRUCTIONS
    ticket_id_pattern: str = r"\b(?:INC|HD|TK|TKT|CASE)[-#]?\d{3,}\b"
    status_values: list[str] = Field(
        default_factory=lambda: ["open", "assigned", "in progress", "resolved", "closed", "pending"]
    )
    priority_values: list[str] = Field(
        default_factory=lambda: ["critical", "high", "medium", "low"]
    )
    date_pattern: str = r"\d{4}[-/]\d{2}[-/]\d{2}"
    import_aliases: dict[str, list[str]] = Field(default_factory=dict)
    selectors: Selectors = Field(default_factory=Selectors)
    field_map: FieldMap = Field(default_factory=FieldMap)
    capabilities: Capabilities = Field(default_factory=Capabilities)
    actions: Actions = Field(default_factory=Actions)
    verified: bool = False
    verified_at: str | None = None
    verified_by: str | None = None
    evidence: list[str] = Field(default_factory=list)


def load_profile(path: str | Path) -> ERPProfile:
    source = Path(path)
    if not source.exists():
        raise AppError(
            code="ERP_PROFILE_MISSING",
            message=f"No ERP profile at {source}.",
            status_code=404,
        )
    try:
        data = json.loads(source.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise AppError(
            code="ERP_PROFILE_INVALID",
            message="ERP profile is not valid JSON.",
            status_code=400,
        ) from exc
    profile = ERPProfile.model_validate(data)
    for logical, target in profile.field_map.model_dump().items():
        if target not in SOURCE_FIELDS:
            raise AppError(
                code="ERP_PROFILE_INVALID",
                message=(
                    f"field_map.{logical} targets unknown field '{target}'. "
                    f"Allowed targets: {', '.join(sorted(SOURCE_FIELDS))}."
                ),
                status_code=400,
            )
    return profile


def mapped_values(profile: ERPProfile, values: dict[str, str]) -> dict:
    """Translate logical fields into SourceTicket fields using the profile map."""
    result: dict = {}
    for logical, target in profile.field_map.model_dump().items():
        value = values.get(logical, "")
        if target in SOURCE_FIELDS and value != "":
            result[target] = value
    return result


def require_verified(profile: ERPProfile) -> None:
    if not profile.verified:
        raise AppError(
            code="ERP_PROFILE_UNVERIFIED",
            message=(
                f"Profile for {profile.organization} has no human-verified selectors. "
                "Run discovery against a signed-in Edge session and review the draft."
            ),
            status_code=409,
        )
