from apps.api.app.config import Settings
from apps.api.app.errors import AppError
from policy import redact
from services.investigation.state import transition
from services.investigation.tools import execute_tool
from services.model_gateway.provider import LocalStubProvider, resolve_provider


def test_state_machine_allows_documented_path():
    state = "Ready"
    for target in (
        "GatheringContext",
        "HistoricalSearch",
        "SimilarSearch",
        "InternalRAG",
        "Propose",
        "AwaitingEmployee",
    ):
        state = transition(state, target)
    assert state == "AwaitingEmployee"


def test_state_machine_rejects_invalid_jump():
    try:
        transition("Ready", "Submitted")
        raise AssertionError("expected AppError")
    except AppError as exc:
        assert exc.code == "INVALID_TRANSITION"


def test_local_routing_defaults_and_redacts():
    settings = Settings()
    provider, decision = resolve_provider(settings)
    assert isinstance(provider, LocalStubProvider)
    assert decision.provider == "local"
    assert decision.redact is True
    assert "password" in redact("password: hunter2")
    assert "hunter2" not in redact("password: hunter2")


def test_cloud_provider_is_never_enabled_by_default():
    settings = Settings(cloud_model_enabled=False)
    _, decision = resolve_provider(settings)
    assert decision.provider == "local"


def test_read_only_tool_works_without_approval():
    result = execute_tool("diagnostics.echo", {"value": "ping ok"})
    assert result["risk"] == "read_only"
    assert result["result"] == "ping ok"


def test_unknown_tool_is_rejected():
    try:
        execute_tool("delete_all_tickets", {})
        raise AssertionError("expected AppError")
    except AppError as exc:
        assert exc.code == "TOOL_NOT_ALLOWED"
