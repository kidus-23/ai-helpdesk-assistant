from pathlib import Path

from services.connectors.base import ApprovedClosure
from services.connectors.edge import AuthenticationRequired, EdgeSessionConnector
from services.connectors.profile import load_profile

ROOT = Path(__file__).resolve().parents[2]
EDGE_SOURCE = (ROOT / "services" / "connectors" / "edge.py").read_text(encoding="utf-8")
DISCOVER_SOURCE = (
    ROOT / "services" / "connectors" / "discover.py"
).read_text(encoding="utf-8")


def test_edge_connector_never_reads_browser_credentials():
    for source, name in ((EDGE_SOURCE, "edge.py"), (DISCOVER_SOURCE, "discover.py")):
        for forbidden in (
            ".cookies(",
            "localStorage",
            "sessionStorage",
            "Authorization",
            "set_extra_http_headers",
            "on_request",
        ):
            assert forbidden not in source, f"{name} contains credential access: {forbidden}"


def test_authentication_required_uses_configured_instructions():
    profile = load_profile(ROOT / "config" / "erp_profiles" / "mmcytech.example.json")
    error = AuthenticationRequired(profile.auth_instructions)
    assert "Microsoft Edge" in error.instructions
    assert "sign in normally" in error.instructions


def test_edge_connector_never_claims_modify_capability():
    profile = load_profile(ROOT / "config" / "erp_profiles" / "mmcytech.example.json")
    connector = EdgeSessionConnector(profile)
    assert connector.capabilities().submit_closure is False
    result = connector.submit_closure(
        "INC-1",
        ApprovedClosure(
            source_id="INC-1",
            issue_identification_method="a",
            problem_description="b",
            solution_provided="c",
        ),
    )
    assert result.status == "MANUAL_EXPORT_REQUIRED"
