"""Client for a locally hosted Edge bridge.

The deployed API never connects to an employee's browser directly. The bridge
runs on the employee's Windows machine, uses their already-signed-in Edge
session, and exposes only the connector port over an authenticated tunnel.
No cookies, tokens, or headers are transferred through this client.
"""

from __future__ import annotations

from datetime import datetime

import httpx

from apps.api.app.errors import AppError

from .base import (
    ActionApprovalContext,
    ApprovedClosure,
    ChangePage,
    ConnectorCapabilities,
    ConnectorHealth,
    SourceTicket,
    SubmissionResult,
    TicketConnector,
    TicketPage,
)
from .profile import ERPProfile

SOURCE_FIELDS = {
    "source_id",
    "title",
    "description",
    "status",
    "priority",
    "assignment_subject",
    "assignment_team",
    "source_updated_at",
    "raw_fields",
    "events",
    "version",
    "sensitivity",
    "ACL",
}


def _source(item: dict) -> SourceTicket:
    data = {key: value for key, value in item.items() if key in SOURCE_FIELDS}
    data["source_updated_at"] = datetime.fromisoformat(data["source_updated_at"])
    data["ACL"] = tuple(data.get("ACL") or [])
    return SourceTicket(**data)


class EdgeBridgeConnector:
    name = "edge_bridge"

    def __init__(self, profile: ERPProfile, base_url: str, token: str) -> None:
        self.profile = profile
        self.base_url = base_url.rstrip("/")
        self.token = token

    def _headers(self) -> dict:
        return {"X-Bridge-Token": self.token}

    def _request(self, method: str, path: str, **kwargs) -> httpx.Response:
        if not self.base_url or not self.token:
            raise AppError(
                code="EDGE_BRIDGE_NOT_CONFIGURED",
                message="EDGE_BRIDGE_URL and EDGE_BRIDGE_TOKEN are required.",
                status_code=503,
            )
        try:
            with httpx.Client(timeout=20.0) as client:
                return client.request(
                    method,
                    f"{self.base_url}{path}",
                    headers=self._headers(),
                    **kwargs,
                )
        except httpx.HTTPError as exc:
            raise AppError(
                code="EDGE_BRIDGE_UNAVAILABLE",
                message="The employee's Edge bridge is unreachable.",
                status_code=503,
            ) from exc

    def capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(
            read_tickets=self.profile.verified and self.profile.capabilities.read_tickets,
            list_changes=self.profile.verified and self.profile.capabilities.list_changes,
            submit_closure=False,
            incremental_sync=False,
        )

    def health(self) -> ConnectorHealth:
        response = self._request("GET", "/health")
        if response.status_code == 401:
            return ConnectorHealth(healthy=False, detail="Bridge token rejected.")
        if response.status_code != 200:
            return ConnectorHealth(healthy=False, detail=f"Bridge returned {response.status_code}.")
        body = response.json()
        return ConnectorHealth(
            healthy=bool(body.get("healthy")) and self.capabilities().read_tickets,
            detail=body.get("detail", "bridge reachable"),
        )

    def list_tickets(self, scope: dict, cursor: str | None = None) -> TicketPage:
        response = self._request(
            "GET",
            "/tickets",
            params={
                "subject": scope.get("subject") or "",
                "teams": ",".join(scope.get("teams") or []),
                "cursor": cursor or "",
            },
        )
        if response.status_code == 401:
            raise AppError(
                code="AUTHENTICATION_REQUIRED",
                message=self.profile.auth_instructions,
                status_code=401,
            )
        if response.status_code != 200:
            raise AppError(
                code="EDGE_BRIDGE_READ_FAILED",
                message=f"Bridge returned {response.status_code}.",
                status_code=502,
            )
        body = response.json()
        return TicketPage(
            items=[_source(item) for item in body.get("items", [])],
            next_cursor=body.get("next_cursor"),
        )

    def get_ticket(self, source_id: str) -> SourceTicket | None:
        response = self._request("GET", f"/tickets/{source_id}")
        if response.status_code == 404:
            return None
        if response.status_code != 200:
            raise AppError("EDGE_BRIDGE_READ_FAILED", f"Bridge returned {response.status_code}.", 502)
        return _source(response.json())

    def list_changes(self, watermark: str | None = None) -> ChangePage:
        response = self._request("GET", "/changes", params={"watermark": watermark or ""})
        if response.status_code != 200:
            raise AppError("EDGE_BRIDGE_READ_FAILED", f"Bridge returned {response.status_code}.", 502)
        body = response.json()
        return ChangePage(
            items=[_source(item) for item in body.get("items", [])],
            watermark=body.get("watermark", ""),
        )

    def submit_closure(
        self,
        source_id: str,
        closure: ApprovedClosure,
        approval: ActionApprovalContext | None = None,
    ) -> SubmissionResult:
        if approval is None or approval.decision != "approved" or not approval.approver:
            raise AppError(
                code="APPROVAL_REQUIRED",
                message="Posting through the employee's session requires explicit approval.",
                status_code=403,
            )
        payload = {
            "source_id": source_id,
            "issue_identification_method": closure.issue_identification_method,
            "problem_description": closure.problem_description,
            "solution_provided": closure.solution_provided,
            "approval": {
                "approver": approval.approver,
                "decision": approval.decision,
                "approved_at": approval.approved_at.isoformat(),
                "scope": approval.scope,
                "source": approval.source,
            },
        }
        response = self._request("POST", "/closure", json=payload)
        if response.status_code != 200:
            raise AppError(
                code="EDGE_BRIDGE_POST_FAILED",
                message=f"Bridge returned {response.status_code}; no ERP mutation claimed.",
                status_code=502,
            )
        body = response.json()
        return SubmissionResult(status=body["status"], detail=body["detail"])
