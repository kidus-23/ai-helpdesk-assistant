from apps.api.app import oidc
from apps.api.app.config import Settings, get_settings
from apps.api.app.main import app

CLAIMS = {
    "sub": "oid-subject",
    "oid": "employee-object-id",
    "name": "Ada Employee",
    "tid": "tenant-1",
    "roles": ["SupportLead"],
    "teams": ["it-support"],
}


def _patch_jwt(monkeypatch):
    monkeypatch.setattr(
        oidc,
        "_discovery",
        lambda url: {
            "issuer": "https://login.microsoftonline.com/{tenantid}/v2.0",
            "jwks_uri": "https://example.org/keys",
        },
    )

    class Key:
        key = "test-public-key"

    class Client:
        def __init__(self, *args, **kwargs):
            return None

        def get_signing_key_from_jwt(self, token):
            return Key()

    monkeypatch.setattr(oidc.jwt, "PyJWKClient", Client)

    def fake_decode(token, key=None, **kwargs):
        if kwargs.get("options", {}).get("verify_signature") is False:
            return {"tid": "tenant-1"}
        assert kwargs.get("audience") == "client-id"
        assert kwargs.get("issuer") == "https://login.microsoftonline.com/tenant-1/v2.0"
        return CLAIMS

    monkeypatch.setattr(oidc.jwt, "decode", fake_decode)


def test_verify_token_checks_audience_and_issuer(monkeypatch):
    _patch_jwt(monkeypatch)
    settings = Settings(
        auth_client_id="client-id",
        auth_issuer_url="https://login.microsoftonline.com/common/v2.0",
    )
    assert oidc.verify_token("a.b.c", settings) == CLAIMS


def test_claims_map_to_least_privilege_principal():
    principal = oidc.principal_from_claims(CLAIMS)
    assert principal.subject == "employee-object-id"
    assert principal.display_name == "Ada Employee"
    assert principal.roles == ["support_lead"]
    assert principal.teams == ["it-support"]
    assert principal.auth_mode == "oidc"


def test_directory_role_names_can_be_mapped_per_organisation(monkeypatch):
    monkeypatch.setenv("AUTH_ROLE_MAP", '{"helpdesk agent": "support_lead"}')
    monkeypatch.setenv("AUTH_ROLES_CLAIM", "directoryRoles")
    claims = dict(CLAIMS)
    claims["directoryRoles"] = ["Helpdesk Agent"]
    principal = oidc.principal_from_claims(claims)
    assert principal.roles == ["support_lead"]


def test_custom_role_map_keeps_builtin_names(monkeypatch):
    monkeypatch.setenv("AUTH_ROLE_MAP", '{"HelpdeskAdmin":"admin"}')
    builtin = dict(CLAIMS)
    builtin["roles"] = ["admin"]
    assert oidc.principal_from_claims(builtin).roles == ["admin"]


def test_production_requires_bearer_token(client, monkeypatch):
    app.dependency_overrides[get_settings] = lambda: Settings(
        app_env="production",
        auth_enabled=True,
        demo_mode=False,
        auth_client_id="client-id",
    )
    try:
        missing = client.get("/api/v1/me")
        assert missing.status_code == 401
        assert missing.json()["code"] == "AUTH_REQUIRED"

        monkeypatch.setattr(oidc, "verify_token", lambda token, settings: CLAIMS)
        response = client.get(
            "/api/v1/me", headers={"Authorization": "Bearer valid-token"}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["principal"]["auth_mode"] == "oidc"
        assert "import:write" in body["policy"]["permissions"]
    finally:
        app.dependency_overrides.pop(get_settings, None)
