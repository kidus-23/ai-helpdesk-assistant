from services.connectors.base import ApprovedClosure
from services.connectors.mock import MockERPConnector


def test_mock_connector_never_claims_modify_capability():
    connector = MockERPConnector()
    capabilities = connector.capabilities()
    assert capabilities.read_tickets is True
    assert capabilities.list_changes is True
    assert capabilities.incremental_sync is True
    assert capabilities.submit_closure is False


def test_mock_submission_is_manual_export_not_erp_mutation():
    connector = MockERPConnector()
    closure = ApprovedClosure(
        source_id="INC-1001",
        issue_identification_method="VPN log showed VPN-4042 after wake",
        problem_description="Tunnel reconnects but internal DNS is unavailable",
        solution_provided="Disabled adapter power saving; user confirmed access",
    )
    result = connector.submit_closure("INC-1001", closure)
    assert result.status == "MANUAL_EXPORT_REQUIRED"
    assert "manual entry" in result.detail.lower()


def test_mock_change_feed_uses_watermark():
    connector = MockERPConnector()
    first = connector.list_changes()
    second = connector.list_changes(watermark=first.watermark)
    assert len(first.items) == 10
    assert second.items == []
    assert second.watermark == first.watermark
