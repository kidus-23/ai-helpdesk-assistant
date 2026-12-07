"""Connector selection from runtime configuration."""

from __future__ import annotations

from apps.api.app.config import Settings
from apps.api.app.errors import AppError

from .base import TicketConnector
from .edge import EdgeSessionConnector
from .edge_bridge import EdgeBridgeConnector
from .mock import MockERPConnector
from .profile import load_profile


def get_connector(settings: Settings) -> TicketConnector:
    if settings.erp_connector == "edge":
        return EdgeSessionConnector(
            load_profile(settings.erp_profile_path), settings.edge_cdp_url
        )
    if settings.erp_connector == "edge_bridge":
        return EdgeBridgeConnector(
            load_profile(settings.erp_profile_path),
            settings.edge_bridge_url,
            settings.edge_bridge_token,
        )
    if settings.erp_connector == "mock":
        return MockERPConnector()
    raise AppError(
        code="ERP_CONNECTOR_UNKNOWN",
        message=f"Unknown ERP connector '{settings.erp_connector}'.",
        status_code=503,
    )


def close_connector(connector: TicketConnector) -> None:
    close = getattr(connector, "close", None)
    if callable(close):
        close()
