"""Microsoft 365 / OIDC token verification and role mapping.

This authenticates the employee to the assistant. It is deliberately separate
from the ERP session: the assistant never signs in to the ERP for the employee
and never reads cookies, tokens, or MFA material from the browser.
"""

from __future__ import annotations

import json
import os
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

ALLOWED_ROLES = {"employee", "support_lead", "admin"}


def _role_map() -> dict[str, str]:
    """Allow an organisation to map its own directory role names."""
    raw = os.getenv("AUTH_ROLE_MAP", "")
    if not raw:
        return ROLE_MAP
    try:
        mapping = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise AppError(
            code="AUTH_ROLE_MAP_INVALID",
            message="AUTH_ROLE_MAP is not valid JSON.",
            status_code=500,
        ) from exc
    # Custom names extend the built-ins; they must not silently remove them.
    result = dict(ROLE_MAP)
    result.update(
        {str(key).strip().lower(): str(value) for key, value in mapping.items()}
    )
    if any(value not in ALLOWED_ROLES for value in result.values()):
        raise AppError(
            code="AUTH_ROLE_MAP_INVALID",
            message="AUTH_ROLE_MAP values must be employee, support_lead or admin.",
            status_code=500,
        )
    return result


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
    role_map = _role_map()
    roles_claim = os.getenv("AUTH_ROLES_CLAIM", "roles")
    teams_claim = os.getenv("AUTH_TEAMS_CLAIM", "teams")
    roles = {
        role_map[str(item).strip().lower()]
        for item in (claims.get(roles_claim) or [])
        if str(item).strip().lower() in role_map
    }
    teams = claims.get(teams_claim) or []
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
