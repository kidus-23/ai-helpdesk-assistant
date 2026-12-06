"""Deterministic mock ERP connector. No network or browser access."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from .base import (
    ApprovedClosure,
    ChangePage,
    ConnectorCapabilities,
    ConnectorHealth,
    SourceTicket,
    SubmissionResult,
    TicketConnector,
    TicketPage,
)


# One base time per process keeps fixture hashes stable across connector instances.
FIXTURE_NOW = datetime.now(timezone.utc)


def _ago(hours: float) -> datetime:
    return FIXTURE_NOW - timedelta(hours=hours)


def _fixtures() -> list[SourceTicket]:
    return [
        SourceTicket(
            source_id="INC-1001",
            title="VPN disconnects after laptop wake",
            description=(
                "After the laptop wakes from sleep the VPN client shows connected "
                "but all internal applications time out. Reconnecting manually restores "
                "access for about an hour. Error event VPN-4042 appears in the client log."
            ),
            status="assigned",
            priority="high",
            assignment_subject="kidus",
            assignment_team="it-support",
            source_updated_at=_ago(2),
            raw_fields={"category": "network", "site": "HQ", "channel": "email"},
            events=[
                {
                    "event_type": "diagnostic",
                    "actor": "kidus",
                    "text": "Checked adapter power management; 'allow computer to turn off device' was enabled.",
                    "occurred_at": _ago(1.8),
                    "outcome": "success",
                },
                {
                    "event_type": "resolution",
                    "actor": "kidus",
                    "text": "Disabled adapter power saving and re-established the tunnel. User confirmed stable access.",
                    "occurred_at": _ago(1.5),
                    "outcome": "success",
                },
            ],
            ACL=("kidus",),
        ),
        SourceTicket(
            source_id="INC-1002",
            title="Shared mailbox missing after profile migration",
            description=(
                "The finance shared mailbox disappeared from Outlook after the profile "
                "migration. The mailbox opens in Outlook Web Access. Error MAPI-0x8004010F "
                "appears when adding it again."
            ),
            status="assigned",
            priority="medium",
            assignment_subject="kidus",
            assignment_team="it-support",
            source_updated_at=_ago(5),
            raw_fields={"category": "outlook", "site": "HQ", "channel": "phone"},
            events=[
                {
                    "event_type": "diagnostic",
                    "actor": "kidus",
                    "text": "Autodiscover returned the on-prem endpoint instead of Exchange Online.",
                    "occurred_at": _ago(4),
                    "outcome": "neutral",
                }
            ],
            ACL=("kidus",),
        ),
        SourceTicket(
            source_id="INC-1003",
            title="Print queue stuck on obsolete driver",
            description=(
                "Print jobs remain in the queue on floor 2. The driver version does not "
                "match the deployment baseline and spooler restarts did not clear the queue."
            ),
            status="assigned",
            priority="low",
            assignment_subject="kidus",
            assignment_team="it-support",
            source_updated_at=_ago(26),
            raw_fields={"category": "printing", "site": "Floor2", "channel": "walk-in"},
            events=[
                {
                    "event_type": "attempt",
                    "actor": "kidus",
                    "text": "Restarted the print spooler and cleared the queue; jobs returned to pending.",
                    "occurred_at": _ago(25),
                    "outcome": "failure",
                }
            ],
            ACL=("kidus",),
        ),
        SourceTicket(
            source_id="INC-1004",
            title="Teams meeting audio cuts out intermittently",
            description=(
                "Audio drops every few minutes during Teams meetings on a specific "
                "conference room device. The issue follows the room, not the laptop."
            ),
            status="assigned",
            priority="high",
            assignment_subject="maya",
            assignment_team="it-support",
            source_updated_at=_ago(3),
            raw_fields={"category": "teams", "site": "Room4", "channel": "chat"},
            events=[],
            ACL=("maya",),
        ),
        SourceTicket(
            source_id="INC-1005",
            title="VPN authentication loop after password change",
            description=(
                "After a password reset the VPN client repeatedly asks for credentials. "
                "Cached credentials in Windows Credential Manager were stale."
            ),
            status="resolved",
            priority="high",
            assignment_subject="maya",
            assignment_team="it-support",
            source_updated_at=_ago(30),
            raw_fields={"category": "network", "site": "Remote", "channel": "email"},
            events=[
                {
                    "event_type": "resolution",
                    "actor": "maya",
                    "text": "Removed stale VPN credentials from Credential Manager and signed in with the current password.",
                    "occurred_at": _ago(29),
                    "outcome": "success",
                }
            ],
            ACL=("maya", "it-support"),
        ),
        SourceTicket(
            source_id="INC-1006",
            title="BitLocker recovery prompt after BIOS update",
            description=(
                "The device asks for the BitLocker recovery key after a firmware update. "
                "The TPM protection state changed and needs re-sealing."
            ),
            status="assigned",
            priority="critical",
            assignment_subject="kidus",
            assignment_team="it-support",
            source_updated_at=_ago(7),
            raw_fields={"category": "security", "site": "HQ", "channel": "phone"},
            events=[],
            ACL=("kidus", "it-support"),
        ),
        SourceTicket(
            source_id="INC-1007",
            title="Excel macro blocked by new policy",
            description=(
                "A departmental workbook is blocked by the macro policy. The file is "
                "signed but the certificate chain is not in the trusted root store."
            ),
            status="assigned",
            priority="medium",
            assignment_subject="kidus",
            assignment_team="it-support",
            source_updated_at=_ago(50),
            raw_fields={"category": "office", "site": "HQ", "channel": "email"},
            events=[
                {
                    "event_type": "resolution",
                    "actor": "kidus",
                    "text": "Deployed the internal code-signing root certificate; the macro runs as expected.",
                    "occurred_at": _ago(48),
                    "outcome": "success",
                }
            ],
            ACL=("kidus",),
        ),
        SourceTicket(
            source_id="INC-1008",
            title="Shared mailbox permissions not applied to new delegate",
            description=(
                "A new delegate cannot send as the shared mailbox. Exchange showed the "
                "permission pending replication; forcing directory sync resolved it."
            ),
            status="resolved",
            priority="medium",
            assignment_subject="kidus",
            assignment_team="it-support",
            source_updated_at=_ago(72),
            raw_fields={"category": "outlook", "site": "HQ", "channel": "email"},
            events=[
                {
                    "event_type": "resolution",
                    "actor": "kidus",
                    "text": "Ran a delta directory sync and rechecked Send As permission in Exchange.",
                    "occurred_at": _ago(70),
                    "outcome": "success",
                }
            ],
            ACL=("kidus", "it-support"),
        ),
        SourceTicket(
            source_id="INC-1009",
            title="Wi-Fi drops on the 6 GHz band",
            description=(
                "A user's laptop roams to a 6 GHz SSID and loses connectivity in the "
                "afternoon. The 5 GHz SSID is stable."
            ),
            status="assigned",
            priority="medium",
            assignment_subject="maya",
            assignment_team="it-support",
            source_updated_at=_ago(9),
            raw_fields={"category": "network", "site": "Remote", "channel": "chat"},
            events=[],
            ACL=("maya",),
        ),
        SourceTicket(
            source_id="INC-1010",
            title="VPN split tunnel DNS leak for internal hostnames",
            description=(
                "Internal hostnames resolve through the public DNS while the VPN is "
                "connected. DNS suffix routing in the VPN profile was missing."
            ),
            status="resolved",
            priority="high",
            assignment_subject="kidus",
            assignment_team="it-support",
            source_updated_at=_ago(96),
            raw_fields={"category": "network", "site": "Remote", "channel": "email"},
            events=[
                {
                    "event_type": "resolution",
                    "actor": "kidus",
                    "text": "Added the internal DNS suffix to the VPN profile and verified resolution with nslookup.",
                    "occurred_at": _ago(94),
                    "outcome": "success",
                }
            ],
            ACL=("kidus", "it-support"),
        ),
    ]


class MockERPConnector:
    name = "mock_erp"

    def __init__(self) -> None:
        self._tickets = _fixtures()

    def capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(
            read_tickets=True,
            list_changes=True,
            submit_closure=False,
            incremental_sync=True,
        )

    def health(self) -> ConnectorHealth:
        return ConnectorHealth(healthy=True, detail="deterministic fixture set available")

    def list_tickets(self, scope: dict, cursor: str | None = None) -> TicketPage:
        start = int(cursor or "0")
        subject = scope.get("subject")
        teams = set(scope.get("teams", []))
        if subject is None and not teams:
            matches = list(self._tickets[start:])
            return TicketPage(items=matches, next_cursor=None)
        else:
            matches = [
                ticket
                for ticket in self._tickets
                if subject in ticket.ACL or teams.intersection(ticket.ACL)
            ]
        page = matches[start : start + 5]
        next_cursor = str(start + 5) if start + 5 < len(matches) else None
        return TicketPage(items=page, next_cursor=next_cursor)

    def get_ticket(self, source_id: str) -> SourceTicket | None:
        for ticket in self._tickets:
            if ticket.source_id == source_id:
                return ticket
        return None

    def list_changes(self, watermark: str | None = None) -> ChangePage:
        offset = int(watermark or "0")
        ordered = sorted(self._tickets, key=lambda t: t.source_updated_at)
        changes = ordered[offset:]
        return ChangePage(items=changes, watermark=str(len(ordered)))

    def submit_closure(
        self,
        source_id: str,
        closure: ApprovedClosure,
        approval=None,
    ) -> SubmissionResult:
        if not self.capabilities().submit_closure:
            return SubmissionResult(
                status="MANUAL_EXPORT_REQUIRED",
                detail="Mock connector cannot mutate an ERP. Export the approved closure for manual entry.",
            )
        return SubmissionResult(status="SUBMITTED", detail="unreachable in mock mode")
