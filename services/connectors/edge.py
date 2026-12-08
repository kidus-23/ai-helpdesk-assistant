"""Read-only connector for an already-signed-in Microsoft Edge session.

Safety boundary: this module connects over CDP to a browser the employee
started and controls. It navigates in that context and reads DOM text only.
It never calls browser cookie/storage APIs, never intercepts requests, never
reads authorization headers, and never signs in on the employee's behalf.
"""

from __future__ import annotations

from datetime import datetime, timezone

from apps.api.app.errors import AppError

from .base import (
    ActionApprovalContext,
    ApprovedClosure,
    ChangePage,
    ConnectorCapabilities,
    ConnectorHealth,
    SourceTicket,
    SubmissionResult,
    TicketPage,
)
from .profile import ERPProfile, mapped_values, require_verified
from services.ingestion.normalize import parse_date


class AuthenticationRequired(Exception):
    """Typed state: no signed-in ERP page exists in the Edge session."""

    def __init__(self, instructions: str) -> None:
        super().__init__(instructions)
        self.instructions = instructions


class EdgeSessionConnector:
    name = "edge_session"

    def __init__(self, profile: ERPProfile, cdp_url: str = "http://127.0.0.1:9222") -> None:
        self.profile = profile
        self.cdp_url = cdp_url
        self._playwright = None
        self._browser = None

    # -- lifecycle ---------------------------------------------------------
    def connect(self) -> None:
        if self._browser is not None:
            return
        from playwright.sync_api import Error as PlaywrightError
        from playwright.sync_api import sync_playwright

        try:
            self._playwright = sync_playwright().start()
            self._browser = self._playwright.chromium.connect_over_cdp(self.cdp_url)
        except PlaywrightError as exc:
            self.close()
            raise AppError(
                code="EDGE_SESSION_UNAVAILABLE",
                message=(
                    "No Microsoft Edge debugging session is reachable. "
                    "The assistant cannot open or authenticate an ERP session for you."
                ),
                status_code=503,
            ) from exc

    def close(self) -> None:
        if self._browser is not None:
            from playwright.sync_api import Error as PlaywrightError

            try:
                self._browser.close()
            except PlaywrightError:
                pass
        if self._playwright is not None:
            self._playwright.stop()
        self._browser = None
        self._playwright = None

    def _signed_in_page(self):
        self.connect()
        for context in self._browser.contexts:
            for page in context.pages:
                if page.url.startswith(self.profile.base_url):
                    return page
        raise AuthenticationRequired(self.profile.auth_instructions)

    # -- port implementation ----------------------------------------------
    def capabilities(self) -> ConnectorCapabilities:
        return ConnectorCapabilities(
            read_tickets=self.profile.verified and self.profile.capabilities.read_tickets,
            list_changes=self.profile.verified and self.profile.capabilities.list_changes,
            submit_closure=(
                self.profile.verified
                and self.profile.capabilities.submit_closure
                and self.profile.actions.post_closure.enabled
                and self.profile.actions.post_closure.verified
            ),
            incremental_sync=False,
        )

    def health(self) -> ConnectorHealth:
        try:
            page = self._signed_in_page()
            return ConnectorHealth(
                healthy=self.capabilities().read_tickets,
                detail=(
                    f"signed-in Edge page at {page.url}; "
                    f"profile verified={self.profile.verified}"
                ),
            )
        except AuthenticationRequired as exc:
            return ConnectorHealth(healthy=False, detail=exc.instructions)
        except AppError as exc:
            return ConnectorHealth(healthy=False, detail=exc.message)

    def list_tickets(self, scope: dict, cursor: str | None = None) -> TicketPage:
        require_verified(self.profile)
        if not self.profile.capabilities.read_tickets:
            raise AppError(
                code="ERP_READ_NOT_PERMITTED",
                message="This organization profile does not permit ticket reads.",
                status_code=403,
            )
        page = self._signed_in_page()
        row_selector = self.profile.selectors.ticket_row
        if not row_selector:
            raise AppError(
                code="ERP_SELECTOR_MISSING",
                message="No verified ticket_row selector in this profile.",
                status_code=409,
            )

        rows = page.locator(row_selector)
        count = rows.count()
        tickets: list[SourceTicket] = []
        for index in range(count):
            row = rows.nth(index)

            def text(selector: str) -> str:
                if not selector:
                    return ""
                located = row.locator(selector)
                return located.first.inner_text().strip() if located.count() else ""

            selectors = self.profile.selectors
            source_id = text(selectors.ticket_id)
            title = text(selectors.title)
            if not source_id or not title:
                continue
            values = {
                "ticket_id": source_id,
                "title": title,
                "status": text(selectors.status) or "unknown",
                "priority": text(selectors.priority) or "normal",
                "assignee": text(selectors.assignee),
                "team": text(selectors.team),
                "updated_at": text(selectors.updated_at),
                "description": text(selectors.description),
            }
            data = mapped_values(self.profile, values)
            for field, default in (
                ("description", ""),
                ("status", "unknown"),
                ("priority", "normal"),
                ("assignment_subject", None),
                ("assignment_team", None),
            ):
                data.setdefault(field, default)
            updated = parse_date(str(data.get("source_updated_at") or "")) or datetime.now(
                timezone.utc
            ).replace(tzinfo=None)
            acl = tuple(
                value
                for value in (values["assignee"], values["team"])
                if value
            )
            try:
                tickets.append(
                    SourceTicket(
                        source_updated_at=updated,
                        raw_fields={"organization": self.profile.organization, "row": index},
                        events=[],
                        ACL=acl,
                        sensitivity="sensitive",
                        **data,
                    )
                )
            except TypeError as exc:
                raise AppError(
                    code="ERP_FIELD_MAP_INVALID",
                    message="The profile field map does not produce a complete ticket.",
                    status_code=409,
                ) from exc
        return TicketPage(items=tickets, next_cursor=None)

    def get_ticket(self, source_id: str) -> SourceTicket | None:
        require_verified(self.profile)
        template = self.profile.detail_url_template
        if not template:
            raise AppError(
                code="ERP_DETAIL_URL_UNKNOWN",
                message="No verified detail URL template exists in this profile.",
                status_code=409,
            )
        page = self._signed_in_page()
        url = template.format(base_url=self.profile.base_url.rstrip("/"), id=source_id)
        detail = None
        try:
            context = page.context
            detail = context.new_page()
            detail.goto(url, wait_until="domcontentloaded", timeout=10000)
            if not detail.url.startswith(self.profile.base_url):
                raise AuthenticationRequired(self.profile.auth_instructions)
            description_selector = self.profile.selectors.description
            description = (
                detail.locator(description_selector).first.inner_text().strip()
                if description_selector and detail.locator(description_selector).count()
                else ""
            )
            data = mapped_values(
                self.profile, {"ticket_id": source_id, "description": description}
            )
            data.setdefault("description", "")
            for field, default in (
                ("status", "unknown"),
                ("priority", "normal"),
                ("assignment_subject", None),
                ("assignment_team", None),
            ):
                data.setdefault(field, default)
            return SourceTicket(
                source_updated_at=datetime.now(timezone.utc).replace(tzinfo=None),
                raw_fields={"detail_url": url, "organization": self.profile.organization},
                events=[],
                ACL=(),
                sensitivity="sensitive",
                **data,
            )
        finally:
            if detail is not None:
                detail.close()

    def list_changes(self, watermark: str | None = None) -> ChangePage:
        tickets = self.list_tickets({}).items
        return ChangePage(items=tickets, watermark=str(len(tickets)))

    def submit_closure(
        self,
        source_id: str,
        closure: ApprovedClosure,
        approval: ActionApprovalContext | None = None,
    ) -> SubmissionResult:
        """Post as the employee, but only with an explicit approval record.

        The action is configured by the organization profile; no selector or
        ERP behavior is assumed. If posting is not explicitly verified, the
        connector falls back to a manual-entry export instead of guessing.
        """
        action = self.profile.actions.post_closure
        if not action.enabled:
            return SubmissionResult(
                status="MANUAL_EXPORT_REQUIRED",
                detail="Employee-attributed posting is disabled in this organization profile.",
            )
        if approval is None or approval.decision != "approved" or not approval.approver:
            raise AppError(
                code="APPROVAL_REQUIRED",
                message="Posting as the employee requires an explicit approval record.",
                status_code=403,
            )
        if not (action.verified and self.profile.verified and self.profile.capabilities.submit_closure):
            raise AppError(
                code="ERP_ACTION_UNVERIFIED",
                message="Posting selectors and capability are not human-verified for this organization.",
                status_code=409,
            )

        fields = {
            action.source_id_field: source_id,
            action.issue_field: closure.issue_identification_method,
            action.problem_field: closure.problem_description,
            action.solution_field: closure.solution_provided,
        }
        if not all(fields) or not action.submit_button:
            raise AppError(
                code="ERP_ACTION_SELECTORS_MISSING",
                message="The profile is missing verified action selectors.",
                status_code=409,
            )

        page = self._signed_in_page()
        if action.open_compose:
            page.locator(action.open_compose).first.click()
        for selector, value in fields.items():
            page.locator(selector).first.fill(value[:4000])
        page.locator(action.submit_button).first.click()
        return SubmissionResult(
            status="SUBMITTED",
            detail=(
                f"Posted as {approval.approver} in the employee's Edge session "
                f"under approval scope {approval.scope}."
            ),
        )
