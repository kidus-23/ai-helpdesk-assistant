"""Microsoft 365 / OIDC token verification and role mapping.

This authenticates the employee to the assistant. It is deliberately separate
from the ERP session: the assistant never signs in to the ERP for the employee
and never reads cookies, tokens, or MFA material from the browser.
"""

from __future__ import annotations

from functools import lru_cache

import httpx
import jwt

from apps.api.app.config import Settings
from apps.api.app.errors import AppError
from contracts import Principal

ROLE_MAP = {
    "employee": "employee",
    "supportemployee": "employee",
    "support lead": "support_lead",
    "supportlead": "support_lead",
    "admin": "admin",
    "administrator": "admin",
    "helpdeskadmin": "admin",
}


@lru_cache(maxsize=8)
def _discovery(issuer_url: str) -> dict:
    url = issuer_url.rstrip("/") + "/.well-known/openid-configuration"
    try:
        response = httpx.get(url, timeout=10.0)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise AppError(
            code="AUTH_DISCOVERY_FAILED",
            message="Identity provider discovery is unavailable.",
            status_code=503,
        ) from exc
    return response.json()


def verify_token(token: str, settings: Settings) -> dict:
    """Verify signature, audience, issuer and expiry; return trusted claims."""
    if not settings.auth_client_id:
        raise AppError(
            code="AUTH_NOT_CONFIGURED",
            message="AUTH_CLIENT_ID is required for OIDC authentication.",
            status_code=503,
        )
    config = _discovery(settings.auth_issuer_url)
    unverified = jwt.decode(token, options={"verify_signature": False})
    tenant = str(unverified.get("tid") or "")
    issuer = str(config.get("issuer", settings.auth_issuer_url)).replace(
        "{tenantid}", tenant
    )
    client = jwt.PyJWKClient(str(config["jwks_uri"]), cache_keys=True)
    key = client.get_signing_key_from_jwt(token)
    try:
        return jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            audience=settings.auth_client_id,
            issuer=issuer,
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except jwt.PyJWTError as exc:
        raise AppError(
            code="AUTH_INVALID_TOKEN",
            message="The identity token failed verification.",
            status_code=401,
        ) from exc


def principal_from_claims(claims: dict) -> Principal:
    """Map verified claims to the assistant's least-privilege RBAC model."""
    roles = {
        ROLE_MAP[str(item).strip().lower()]
        for item in (claims.get("roles") or [])
        if str(item).strip().lower() in ROLE_MAP
    }
    teams = claims.get("teams") or []
    if isinstance(teams, str):
        teams = [item.strip() for item in teams.split(",") if item.strip()]
    subject = str(claims.get("oid") or claims.get("sub") or "")
    if not subject:
        raise AppError(
            code="AUTH_INVALID_TOKEN",
            message="The identity token has no subject.",
            status_code=401,
        )
    return Principal(
        subject=subject,
        display_name=str(claims.get("name") or subject),
        tenant=str(claims.get("tid") or "m365"),
        roles=sorted(roles) or ["employee"],
        teams=[str(item) for item in teams],
        auth_mode="oidc",
    )
