"""Connector port. No implementation may exceed its declared capabilities."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class ConnectorCapabilities:
    read_tickets: bool
    list_changes: bool
    submit_closure: bool
    incremental_sync: bool


@dataclass(frozen=True)
class ConnectorHealth:
    healthy: bool
    detail: str


@dataclass
class SourceTicket:
    source_id: str
    title: str
    description: str
    status: str
    priority: str
    assignment_subject: str | None
    assignment_team: str | None
    source_updated_at: datetime
    raw_fields: dict = field(default_factory=dict)
    events: list[dict] = field(default_factory=list)
    version: int = 1
    sensitivity: str = "sensitive"
    ACL: tuple[str, ...] = field(default_factory=tuple)


@dataclass
class TicketPage:
    items: list[SourceTicket]
    next_cursor: str | None = None


@dataclass
class ChangePage:
    items: list[SourceTicket]
    watermark: str


@dataclass
class ApprovedClosure:
    source_id: str
    issue_identification_method: str
    problem_description: str
    solution_provided: str


@dataclass
class SubmissionResult:
    status: str
    detail: str


@dataclass(frozen=True)
class ActionApprovalContext:
    """Proof that a specific employee explicitly approved this mutation."""

    approver: str
    decision: str
    approved_at: datetime
    scope: str
    source: str


class TicketConnector(Protocol):
    name: str

    def capabilities(self) -> ConnectorCapabilities: ...

    def health(self) -> ConnectorHealth: ...

    def list_tickets(self, scope: dict, cursor: str | None = None) -> TicketPage: ...

    def get_ticket(self, source_id: str) -> SourceTicket | None: ...

    def list_changes(self, watermark: str | None = None) -> ChangePage: ...

    def submit_closure(
        self,
        source_id: str,
        closure: ApprovedClosure,
        approval: ActionApprovalContext | None = None,
    ) -> SubmissionResult: ...
