"""Read-only DOM discovery: propose selectors for human review.

This never writes a verified profile and never reads cookies, storage, tokens,
or network headers. It samples visible text and element attributes only.
"""

from __future__ import annotations

import re

from apps.api.app.errors import AppError

from .edge import AuthenticationRequired, EdgeSessionConnector
from .profile import ERPProfile

DEFAULT_ID_PATTERN = r"\b(?:INC|HD|TK|TKT|CASE)[-#]?\d{3,}\b"
DEFAULT_DATE_PATTERN = r"\d{4}[-/]\d{2}[-/]\d{2}"

_PROBE = """() => {
  const result = [];
  const nodes = Array.from(document.querySelectorAll('[id],[data-testid],[class]')).slice(0, 3000);
  for (const el of nodes) {
    const text = (el.innerText || '').trim();
    if (!text || text.length > 400) continue;
    const id = el.id ? '#' + CSS.escape(el.id) : '';
    const testid = el.getAttribute('data-testid');
    const cls = (typeof el.className === 'string' ? el.className : '');
    const classSelector = cls.trim().split(/\\s+/).slice(0, 3)
      .filter(Boolean).map(c => '.' + CSS.escape(c)).join('');
    result.push({
      tag: el.tagName.toLowerCase(),
      id,
      testid: testid ? '[data-testid="' + testid + '"]' : '',
      classSelector,
      text: text.slice(0, 160)
    });
  }
  return result;
}"""


def _selector_for(item: dict) -> str:
    return item.get("testid") or item.get("id") or item.get("classSelector") or item.get("tag", "")


def discover_candidates(connector: EdgeSessionConnector) -> dict:
    """Return an unverified draft profile derived from the visible DOM."""
    try:
        page = connector._signed_in_page()
    except AuthenticationRequired as exc:
        raise AppError(
            code="AUTHENTICATION_REQUIRED",
            message=exc.instructions,
            status_code=401,
        ) from exc
    except AppError:
        raise

    profile = connector.profile
    id_pattern = re.compile(profile.ticket_id_pattern or DEFAULT_ID_PATTERN, re.I)
    date_pattern = re.compile(profile.date_pattern or DEFAULT_DATE_PATTERN)
    status_words = {word.strip().lower() for word in profile.status_values}
    priority_words = {word.strip().lower() for word in profile.priority_values}

    nodes = page.evaluate(_PROBE)
    draft: dict[str, str] = {}
    evidence: list[str] = []
    for item in nodes:
        text = item.get("text", "")
        lowered = text.lower()
        selector = _selector_for(item)
        if not selector:
            continue
        if "ticket_id" not in draft and id_pattern.search(text):
            draft["ticket_id"] = selector
        elif "status" not in draft and lowered.strip() in status_words:
            draft["status"] = selector
        elif "priority" not in draft and lowered.strip() in priority_words:
            draft["priority"] = selector
        elif "updated_at" not in draft and date_pattern.search(text):
            draft["updated_at"] = selector
        elif "title" not in draft and 20 <= len(text) <= 160 and lowered.strip() not in status_words:
            draft["title"] = selector
        if len(evidence) < 20:
            evidence.append(f"{selector}: {text[:120]}")

    return {
        "organization": profile.organization,
        "base_url": profile.base_url,
        "login_url": profile.login_url,
        "session_mode": "edge_cdp",
        "detail_url_template": profile.detail_url_template,
        "auth_instructions": profile.auth_instructions,
        "ticket_id_pattern": profile.ticket_id_pattern,
        "status_values": profile.status_values,
        "priority_values": profile.priority_values,
        "date_pattern": profile.date_pattern,
        "import_aliases": profile.import_aliases,
        "selectors": {
            "ticket_row": "",
            "ticket_id": draft.get("ticket_id", ""),
            "title": draft.get("title", ""),
            "status": draft.get("status", ""),
            "priority": draft.get("priority", ""),
            "assignee": "",
            "team": "",
            "updated_at": draft.get("updated_at", ""),
            "detail_link": "",
            "description": "",
            "event_item": "",
        },
        "field_map": profile.field_map.model_dump(),
        "capabilities": profile.capabilities.model_dump(),
        "verified": False,
        "verified_at": None,
        "verified_by": None,
        "evidence": evidence,
        "review_note": (
            "Draft only. A human must confirm each selector against the live "
            "screen, add ticket_row/detail_link/description/assignee selectors, "
            "and set verified=true before the read connector will use them."
        ),
    }
