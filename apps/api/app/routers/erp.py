"""ERP connector status and human-reviewed discovery."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from contracts import Principal

from ..audit import emit
from ..auth import require_permission
from ..config import get_settings
from ..db import SessionLocal
from ..errors import AppError
from services.connectors.discover import discover_candidates
from services.connectors.profile import load_profile
from services.connectors.registry import close_connector, get_connector

router = APIRouter(prefix="/erp", tags=["erp"])
admin = require_permission("audit:read")


def _connector():
    settings = get_settings()
    return get_connector(settings), load_profile(settings.erp_profile_path)


@router.get("/status")
def status(user: Principal = Depends(admin)) -> dict:
    settings = get_settings()
    if settings.erp_connector != "edge":
        return {
            "connector": settings.erp_connector,
            "state": "mock",
            "detail": "Live ERP integration is disabled by ERP_CONNECTOR.",
        }
    connector, profile = _connector()
    try:
        health = connector.health()
        state = "ready" if health.healthy else "authentication_required"
        return {
            "connector": connector.name,
            "state": state,
            "detail": health.detail,
            "organization": profile.organization,
            "profile_verified": profile.verified,
            "instructions": profile.auth_instructions,
        }
    finally:
        close_connector(connector)


@router.get("/profile")
def profile_view(user: Principal = Depends(admin)) -> dict:
    _, profile = _connector()
    return profile.model_dump()


@router.post("/discover")
def discover(request: Request, user: Principal = Depends(admin)) -> dict:
    settings = get_settings()
    if settings.erp_connector != "edge":
        raise AppError(
            code="ERP_DISCOVERY_LOCAL_ONLY",
            message=(
                "DOM discovery must run where the signed-in Edge session lives. "
                "Use the local bridge's POST /discover endpoint and review its draft."
            ),
            status_code=409,
        )
    connector, _ = _connector()
    try:
        draft = discover_candidates(connector)
    except AuthenticationRequired as exc:
        raise AppError(
            code="AUTHENTICATION_REQUIRED",
            message=exc.instructions,
            status_code=401,
            retry_guidance="Sign in to the ERP in Microsoft Edge, then retry.",
        ) from exc
    finally:
        close_connector(connector)

    with SessionLocal() as db:
        emit(
            db,
            correlation_id=getattr(request.state, "correlation_id", "unknown"),
            actor=user.subject,
            action="erp.discover",
            resource=connector.profile.base_url,
            decision="allowed",
            metadata={"candidates": len(draft["evidence"]), "verified": False},
        )
        db.commit()
    return draft
