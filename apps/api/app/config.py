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
    erp_connector: str = os.getenv("ERP_CONNECTOR", "mock")
    model_default_provider: str = os.getenv("MODEL_DEFAULT_PROVIDER", "local")
    cloud_model_enabled: bool = os.getenv("CLOUD_MODEL_ENABLED", "false").lower() == "true"
    data_routing_policy: str = os.getenv("DATA_ROUTING_POLICY", "local_sensitive")
    cors_origins: tuple[str, ...] = (
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    )


def get_settings() -> Settings:
    return Settings()
