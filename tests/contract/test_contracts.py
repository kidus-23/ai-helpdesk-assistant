from datetime import datetime, timezone

import pytest
from pydantic import ValidationError

from contracts import (
    AuthorizationDecision,
    CONTRACT_VERSION,
    Provenance,
    TicketDetail,
    TicketSummary,
)
from policy import POLICY_VERSION, freshness_status, permits, require, route


def test_contract_version_is_v1():
    assert CONTRACT_VERSION == "v1"


def _provenance() -> Provenance:
    return Provenance(
        source_system="mock_erp",
        source_ticket_id="INC-1001",
        source_type="mock_erp",
        cached_at=datetime(2026, 10, 21, 9, 0, tzinfo=timezone.utc),
    )


def _summary(**overrides) -> TicketSummary:
    payload = dict(
        id="t-1",
        source_ticket_id="INC-1001",
        title="VPN drops after reconnect",
        status="assigned",
        priority="high",
        source_type="mock_erp",
        source_updated_at=datetime(2026, 10, 21, 9, 0, tzinfo=timezone.utc),
        cached_at=datetime(2026, 10, 21, 9, 0, tzinfo=timezone.utc),
        freshness_status="fresh",
        provenance=_provenance(),
        authorization_decision=AuthorizationDecision(
            allowed=True,
            principal="kidus",
            policy_version=POLICY_VERSION,
            reason="direct assignment",
        ),
    )
    payload.update(overrides)
    return TicketSummary(**payload)


def test_ticket_summary_round_trip():
    restored = TicketSummary.model_validate(_summary().model_dump())
    assert restored.source_ticket_id == "INC-1001"
    assert restored.authorization_decision.allowed is True


def test_ticket_detail_requires_description():
    with pytest.raises(ValidationError):
        TicketDetail(**_summary().model_dump())


def test_invalid_freshness_value_rejected():
    with pytest.raises(ValidationError):
        _summary(freshness_status="yesterday")


def test_rbac_deny_by_default():
    assert permits(["employee"], "ticket:read")
    assert not permits(["employee"], "import:write")
    assert not permits(["unknown"], "ticket:read")
    with pytest.raises(PermissionError):
        require(["employee"], "audit:read")


def test_routing_keeps_sensitive_local():
    decision = route("sensitive", cloud_enabled=True)
    assert decision.provider == "local"
    assert decision.redact is True
    assert decision.policy_version == POLICY_VERSION


def test_freshness_boundary():
    now = datetime(2026, 10, 21, 10, 0, tzinfo=timezone.utc)
    moment = datetime(2026, 10, 21, 9, 56, tzinfo=timezone.utc)
    assert freshness_status(moment, moment, now=now, max_age_seconds=300) == "fresh"
    assert freshness_status(moment, moment, now=now, max_age_seconds=60) == "stale"
    assert freshness_status(None, moment, now=now) == "unknown"
