import json

import httpx
import pytest
from test_auth import Store

from seldon_sdk.auth import Login
from seldon_sdk.errors import SeldonAuthError, SeldonConfigError
from seldon_sdk.installation_auth import InstallationLogin

IDENTITY = {
    "workspace_id": "workspace-7",
    "operator_id": "operator-9",
    "role": "owner",
    "deployment_profile": "self_hosted",
}
TOKEN = "sht_opaque-token.secret"


def test_installation_login_reopens_scoped_keychain_and_revalidates(tmp_path, monkeypatch):
    monkeypatch.setenv("SELDON_INSTALLATION_TOKEN", TOKEN)
    requests = []
    revoked = False

    def respond(request):
        requests.append(request)
        assert request.url == "https://customer.example/v1/seldon/installation/session"
        assert request.headers["authorization"] == "Bearer " + TOKEN
        return httpx.Response(401 if revoked else 200, json=IDENTITY)

    store = Store()
    with httpx.Client(transport=httpx.MockTransport(respond)) as http:
        session = InstallationLogin(
            "https://customer.example", store=store, config_dir=tmp_path, http=http
        )
        result = session.login(lambda _: None)
        assert result["persisted"] is True
        assert result["workspace"] == "workspace-7"
        assert result["user_id"] == "operator-9"
        assert TOKEN not in json.dumps(result)
        monkeypatch.delenv("SELDON_INSTALLATION_TOKEN")
        reopened = InstallationLogin(
            "https://customer.example", store=store, config_dir=tmp_path, http=http
        )
        assert reopened.access_token() == TOKEN
        assert (
            reopened.key
            != Login("https://customer.example", store=store, config_dir=tmp_path, http=http).key
        )
        other = InstallationLogin(
            "https://other.example", store=store, config_dir=tmp_path, http=http
        )
        with pytest.raises(SeldonAuthError, match="login_required"):
            other.access_token()
        revoked = True
        with pytest.raises(SeldonAuthError, match="installation_token_rejected"):
            reopened.access_token()
        assert all(request.url.host == "customer.example" for request in requests)
        assert reopened.logout()["local_credentials_deleted"] is True
        assert store.get(reopened.key) is None
    assert all(TOKEN not in path.read_text() for path in tmp_path.rglob("*") if path.is_file())


def test_installation_tokens_require_customer_origin_before_io(monkeypatch):
    monkeypatch.setenv("SELDON_INSTALLATION_TOKEN", TOKEN)
    with pytest.raises(SeldonConfigError, match="installation_origin_required"):
        InstallationLogin("https://api.seldon-ai.com")


def test_private_keyfile_is_supported_but_permissive_file_is_rejected(tmp_path, monkeypatch):
    monkeypatch.delenv("SELDON_INSTALLATION_TOKEN", raising=False)
    keyfile = tmp_path / "installation.key"
    keyfile.write_text(TOKEN + "\n")
    keyfile.chmod(0o600)
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=IDENTITY))
    ) as http:
        session = InstallationLogin("https://customer.example", token_file=keyfile, http=http)
        assert session.access_token() == TOKEN
        keyfile.chmod(0o644)
        with pytest.raises(SeldonConfigError, match="installation_token_file_unsafe"):
            InstallationLogin(
                "https://customer.example", token_file=keyfile, http=http
            ).access_token()


@pytest.mark.parametrize("status", [302, 503])
def test_authentication_does_not_follow_redirects_or_expose_dependency_body(status, monkeypatch):
    monkeypatch.setenv("SELDON_INSTALLATION_TOKEN", TOKEN)
    seen = []

    def respond(request):
        seen.append(request)
        return httpx.Response(
            status,
            text="secret backend details",
            headers={"Location": "https://other.example/steal"},
        )

    with httpx.Client(transport=httpx.MockTransport(respond), follow_redirects=True) as http:
        session = InstallationLogin("https://customer.example", http=http)
        with pytest.raises(SeldonAuthError, match="authentication_unavailable") as caught:
            session.access_token()
    assert len(seen) == 1
    assert "secret" not in str(caught.value)


def test_serving_key_cannot_authorize_management(monkeypatch):
    monkeypatch.setenv("SELDON_INSTALLATION_TOKEN", "sk_serving-secret")
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: pytest.fail("must reject before I/O"))
    ) as http:
        with pytest.raises(SeldonAuthError, match="installation_token_rejected"):
            InstallationLogin("https://customer.example", http=http).access_token()


def test_cli_explicit_installation_mode_uses_customer_identity_without_secret_output(
    monkeypatch, capsys, tmp_path
):
    from seldon_sdk import cli

    monkeypatch.setenv("SELDON_INSTALLATION_TOKEN", TOKEN)
    with httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, json=IDENTITY))
    ) as http:

        def session(origin, **kwargs):
            return InstallationLogin(
                origin, **kwargs, store=Store(), config_dir=tmp_path, http=http
            )

        monkeypatch.setattr(cli, "InstallationLogin", session)
        assert (
            cli.main(
                ["--auth-mode", "installation", "--base-url", "https://customer.example", "whoami"]
            )
            == 0
        )
    output = capsys.readouterr().out
    assert json.loads(output)["workspace"] == "workspace-7"
    assert TOKEN not in output


def test_keyfile_symlink_and_ambiguous_sources_rejected(tmp_path, monkeypatch):
    monkeypatch.delenv("SELDON_INSTALLATION_TOKEN", raising=False)
    path = tmp_path / "secret"
    path.write_text(TOKEN)
    path.chmod(0o600)
    link = tmp_path / "link"
    link.symlink_to(path)
    with pytest.raises(SeldonConfigError, match="installation_token_file_unsafe"):
        InstallationLogin("https://customer.example", token_file=link).access_token()
    monkeypatch.setenv("SELDON_INSTALLATION_TOKEN", TOKEN)
    with pytest.raises(SeldonConfigError, match="installation_token_sources_conflict"):
        InstallationLogin("https://customer.example", token_file=path).access_token()
