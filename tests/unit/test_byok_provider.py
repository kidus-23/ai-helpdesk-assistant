import httpx
import pytest

from apps.api.app.config import Settings
from apps.api.app.errors import AppError
from services.model_gateway import provider as provider_module
from services.model_gateway.provider import ByokChatProvider, LocalStubProvider, resolve_provider


def test_default_routing_never_uses_byok():
    provider, decision = resolve_provider(Settings())
    assert isinstance(provider, LocalStubProvider)
    assert decision.provider == "local"


def test_byok_requires_explicit_opt_in_policy():
    settings = Settings(
        data_routing_policy="local_sensitive",
        byok_provider_enabled=True,
        byok_api_key="sk-secret",
        byok_base_url="https://api.example.org/v1",
        byok_model="test-model",
    )
    provider, _ = resolve_provider(settings)
    assert isinstance(provider, LocalStubProvider)


def test_byok_uses_own_key_and_redacts_prompt(monkeypatch):
    captured: dict = {}

    class FakeResponse:
        def raise_for_status(self):
            return None

        def json(self):
            return {"choices": [{"message": {"content": "generated text"}}]}

    class FakeClient:
        def __init__(self, *args, **kwargs):
            return None

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def post(self, url, json, headers):
            captured.update(url=url, json=json, headers=headers)
            return FakeResponse()

    monkeypatch.setattr(provider_module.httpx, "Client", FakeClient)
    settings = Settings(
        data_routing_policy="byok_optin",
        byok_provider_enabled=True,
        byok_base_url="https://api.example.org/v1",
        byok_chat_path="/chat/completions",
        byok_model="test-model",
        byok_api_key="sk-secret",
    )
    provider, decision = resolve_provider(settings)
    assert isinstance(provider, ByokChatProvider)
    assert decision.provider == "byok"

    result = provider.generate("password: hunter2 fix the VPN", [])
    assert result == "generated text"
    assert captured["url"] == "https://api.example.org/v1/chat/completions"
    assert captured["headers"]["Authorization"] == "Bearer sk-secret"
    assert "hunter2" not in captured["json"]["messages"][1]["content"]
    assert "sk-secret" not in repr(provider)


def test_byok_error_does_not_leak_key(monkeypatch):
    class FailingClient:
        def __init__(self, *args, **kwargs):
            return None

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return None

        def post(self, url, json, headers):
            raise httpx.HTTPError("failed with sk-secret")

    monkeypatch.setattr(provider_module.httpx, "Client", FailingClient)
    settings = Settings(
        data_routing_policy="byok_optin",
        byok_provider_enabled=True,
        byok_base_url="https://api.example.org/v1",
        byok_model="test-model",
        byok_api_key="sk-secret",
    )
    with pytest.raises(AppError) as exc:
        resolve_provider(settings)[0].generate("VPN issue", [])
    assert exc.value.code == "BYOK_REQUEST_FAILED"
    assert "sk-secret" not in exc.value.message
