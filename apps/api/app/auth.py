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
from .errors import AppError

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


def _unauthorized(request: Request, code: str, message: str) -> None:
    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail={
            "code": code,
            "message": message,
            "correlation_id": getattr(request.state, "correlation_id", "unknown"),
        },
    )


def get_current_user(
    request: Request,
    x_demo_user: str | None = Header(default=None, alias="X-Demo-User"),
    authorization: str | None = Header(default=None, alias="Authorization"),
    settings: Settings = Depends(get_settings),
) -> Principal:
    correlation = getattr(request.state, "correlation_id", "unknown")
    # FastAPI injects strings; direct calls in tests see the Header default object.
    if not isinstance(x_demo_user, str):
        x_demo_user = None
    if not isinstance(authorization, str):
        authorization = None
    # The demo header is opt-in for local development only. Any deployed default,
    # and any request carrying an Authorization header, must go through OIDC.
    if (
        settings.app_env == "production"
        or settings.auth_enabled
        or not settings.demo_mode
        or authorization
    ):
        if not authorization or not authorization.lower().startswith("bearer "):
            _unauthorized(
                request,
                "AUTH_REQUIRED",
                "Sign in with Microsoft 365 to use this assistant.",
            )
        from .oidc import principal_from_claims, verify_token

        token = authorization.split(" ", 1)[1].strip()
        try:
            claims = verify_token(token, settings)
            return principal_from_claims(claims)
        except AppError as exc:
            raise HTTPException(
                status_code=exc.status_code,
                detail={
                    "code": exc.code,
                    "message": exc.message,
                    "correlation_id": correlation,
                },
            ) from exc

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
