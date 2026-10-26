"""Identity resolution and permission dependencies.

Development identity is a temporary shim. Production refuses it outright so it
can never be mistaken for Microsoft 365 authentication.
"""

from __future__ import annotations

from fastapi import Depends, Header, HTTPException, Request, status
from contracts import Principal
from policy.rbac import Permission
from policy.rbac import require as policy_require

from .config import Settings, get_settings

_DEMO_USERS: dict[str, Principal] = {
    "kidus": Principal(
        subject="kidus",
        display_name="Kidus",
        roles=["employee"],
        teams=["it-support"],
    ),
    "maya": Principal(
        subject="maya",
        display_name="Maya",
        roles=["employee"],
        teams=["it-support"],
    ),
    "admin": Principal(
        subject="admin",
        display_name="Support Lead",
        roles=["support_lead", "admin"],
        teams=["it-support"],
    ),
}


def get_current_user(
    request: Request,
    x_demo_user: str | None = Header(default=None, alias="X-Demo-User"),
    settings: Settings = Depends(get_settings),
) -> Principal:
    if settings.app_env == "production":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "AUTH_MODE_DISABLED",
                "message": "Development identity is disabled. Sign in with Microsoft 365.",
                "correlation_id": getattr(request.state, "correlation_id", "unknown"),
            },
        )
    subject = (x_demo_user or request.headers.get("x-demo-user") or "kidus").lower()
    user = _DEMO_USERS.get(subject)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "UNKNOWN_PRINCIPAL",
                "message": "Unknown development identity.",
                "correlation_id": getattr(request.state, "correlation_id", "unknown"),
            },
        )
    return user


def require_permission(permission: Permission):
    def dependency(user: Principal = Depends(get_current_user)) -> Principal:
        try:
            policy_require(user.roles, permission)
        except PermissionError as exc:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "code": "PERMISSION_DENIED",
                    "message": str(exc),
                    "correlation_id": "policy",
                },
            ) from exc
        return user

    return dependency
