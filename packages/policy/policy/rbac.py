"""Role-based access policy. Deny by default.

This is the authoritative permission table used by API dependencies and
service-layer checks. The model is never asked to make an authorization
decision.
"""

from __future__ import annotations

from typing import Literal

POLICY_VERSION = "2026-10-21"

Role = Literal["employee", "support_lead", "admin"]
Permission = Literal[
    "ticket:read",
    "ticket:refresh",
    "import:write",
    "search:read",
    "investigation:write",
    "action:execute_readonly",
    "action:execute_modifying",
    "closure:write",
    "closure:approve",
    "audit:read",
]

_ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    "employee": frozenset(
        {
            "ticket:read",
            "ticket:refresh",
            "search:read",
            "investigation:write",
            "action:execute_readonly",
            "action:execute_modifying",
            "closure:write",
            "closure:approve",
        }
    ),
    "support_lead": frozenset(
        {
            "ticket:read",
            "ticket:refresh",
            "import:write",
            "search:read",
            "investigation:write",
            "action:execute_readonly",
            "action:execute_modifying",
            "closure:write",
            "closure:approve",
            "audit:read",
        }
    ),
    "admin": frozenset(
        {
            "ticket:read",
            "ticket:refresh",
            "import:write",
            "search:read",
            "investigation:write",
            "action:execute_readonly",
            "action:execute_modifying",
            "closure:write",
            "closure:approve",
            "audit:read",
        }
    ),
}


def permits(roles: list[str], permission: Permission) -> bool:
    """Return True only when at least one role grants the permission."""
    return any(permission in _ROLE_PERMISSIONS.get(role, frozenset()) for role in roles)


def permissions_for(roles: list[str]) -> list[str]:
    """Return the effective, deduplicated permission names for a role set."""
    granted: set[str] = set()
    for role in roles:
        granted.update(item for item in _ROLE_PERMISSIONS.get(role, frozenset()))
    return sorted(granted)


def require(roles: list[str], permission: Permission) -> None:
    """Raise PermissionError when the permission is not granted."""
    if not permits(roles, permission):
        raise PermissionError(f"{permission} denied by policy {POLICY_VERSION}")
