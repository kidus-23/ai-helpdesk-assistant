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
    ticket_id: str = "source_ticket_id"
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
    return ERPProfile.model_validate(data)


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
