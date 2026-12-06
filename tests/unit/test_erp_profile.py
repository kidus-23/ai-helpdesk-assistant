import json
from pathlib import Path

import pytest

from apps.api.app.errors import AppError
from services.connectors.edge import EdgeSessionConnector
from services.connectors.profile import ERPProfile, load_profile, require_verified

PROFILE_PATH = Path(__file__).resolve().parents[2] / "config" / "erp_profiles" / "mmcytech.example.json"


def test_example_profile_loads_and_is_unverified():
    profile = load_profile(PROFILE_PATH)
    assert profile.organization == "MMCY Technology"
    assert profile.verified is False
    assert profile.selectors.ticket_row == ""
    assert "Medra - Login" in " ".join(profile.evidence)


def test_profile_contains_no_secret_fields():
    raw = json.loads(PROFILE_PATH.read_text(encoding="utf-8"))
    serialized = json.dumps(raw).lower()
    for forbidden in ("cookie", "authorization", "bearer", "api_key", "password", "token"):
        assert forbidden not in serialized


def test_read_connector_refuses_unverified_profile():
    profile = load_profile(PROFILE_PATH)
    connector = EdgeSessionConnector(profile)
    assert connector.capabilities().read_tickets is False
    with pytest.raises(AppError) as exc:
        connector.list_tickets({})
    assert exc.value.code == "ERP_PROFILE_UNVERIFIED"


def test_require_verified_rejects_empty_selectors():
    profile = ERPProfile(organization="Other Org", base_url="https://erp.example.org")
    with pytest.raises(AppError) as exc:
        require_verified(profile)
    assert exc.value.code == "ERP_PROFILE_UNVERIFIED"
