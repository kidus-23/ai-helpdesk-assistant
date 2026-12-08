"""Runtime configuration. Values come from the environment, never from code."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development")
    database_url: str = os.getenv(
        "DATABASE_URL", f"sqlite:///{ROOT / 'data' / 'helpdesk.db'}"
    )
    freshness_max_age_seconds: int = int(
        os.getenv("FRESHNESS_MAX_AGE_SECONDS", "300")
    )
    erp_refresh_min_interval_seconds: int = int(
        os.getenv("ERP_REFRESH_MIN_INTERVAL_SECONDS", "300")
    )
    auth_enabled: bool = os.getenv("AUTH_ENABLED", "false").lower() == "true"
    # Local-only identity shim. Must be explicitly enabled; it must never be the
    # default for a deployed instance because the identity comes from a header.
    demo_mode: bool = os.getenv("DEMO_MODE", "false").lower() == "true"
    auth_issuer_url: str = os.getenv(
        "AUTH_ISSUER_URL", "https://login.microsoftonline.com/common/v2.0"
    )
    auth_client_id: str = os.getenv("AUTH_CLIENT_ID", "")
    erp_connector: str = os.getenv("ERP_CONNECTOR", "mock")
    erp_profile_path: str = os.getenv(
        "ERP_PROFILE_PATH", "config/erp_profiles/mmcytech.example.json"
    )
    edge_cdp_url: str = os.getenv("EDGE_CDP_URL", "http://127.0.0.1:9222")
    edge_bridge_url: str = os.getenv("EDGE_BRIDGE_URL", "")
    edge_bridge_token: str = os.getenv("EDGE_BRIDGE_TOKEN", "")
    model_default_provider: str = os.getenv("MODEL_DEFAULT_PROVIDER", "local")
    cloud_model_enabled: bool = os.getenv("CLOUD_MODEL_ENABLED", "false").lower() == "true"
    data_routing_policy: str = os.getenv("DATA_ROUTING_POLICY", "local_sensitive")
    byok_provider_enabled: bool = (
        os.getenv("BYOK_PROVIDER_ENABLED", "false").lower() == "true"
    )
    byok_base_url: str = os.getenv("BYOK_BASE_URL", "")
    byok_chat_path: str = os.getenv("BYOK_CHAT_PATH", "/chat/completions")
    byok_model: str = os.getenv("BYOK_MODEL", "")
    byok_api_key: str = os.getenv("BYOK_API_KEY", "")
    cors_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
    )


def get_settings() -> Settings:
    return Settings()
