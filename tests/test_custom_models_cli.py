import json
from uuid import uuid4

import httpx
import pytest
from test_cli import Session

from seldon_sdk.cli import main


@pytest.mark.parametrize("auth_kind", ["bearer", "api_key"])
def test_mounted_registration_uses_server_contract_without_reading_key(
    tmp_path, monkeypatch, capsys, auth_kind
):
    config = {
        "name": "private",
        "endpoint_url": "https://model.test/v1/chat/completions",
        "auth_kind": auth_kind,
        "upstream_model": "private",
        "capabilities": ["chat"],
        "context_length": 8192,
        "max_output_tokens": 128,
        "mounted_secret": {"name": "model_key", "version": "v1"},
    }
    path = tmp_path / "model.json"
    path.write_text(json.dumps(config))
    from seldon_sdk import custom_models

    original_get = custom_models.os.environ.get

    def get(name, *args):
        assert name != "SELDON_MODEL_API_KEY", "mounted references must not read a raw key"
        return original_get(name, *args)

    monkeypatch.setattr(custom_models.os.environ, "get", get)
    calls = []

    def handler(request):
        calls.append(request)
        assert request.method == "POST"
        assert request.url.path == "/v1/seldon/byok/custom-models"
        # Exact wire shape: the server forbids secret_ref and expects no raw key.
        assert json.loads(request.content) == config
        return httpx.Response(201, json={"offering_revision_id": str(uuid4()), "enabled": False})

    assert main(["models", "register", "--config", str(path)], login=Session(handler)) == 0
    assert len(calls) == 1
    assert json.loads(capsys.readouterr().out)["enabled"] is False


def test_unsupported_secret_ref_alias_fails_before_network(tmp_path, capsys):
    path = tmp_path / "model.json"
    path.write_text(
        json.dumps({"auth_kind": "bearer", "secret_ref": {"name": "model_key", "version": "v1"}})
    )
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(422, json={"error": "invalid_request"})

    assert main(["models", "register", "--config", str(path)], login=Session(handler)) == 2
    assert not calls
    assert "model_config_invalid" in capsys.readouterr().err


def test_registration_uses_environment_secret_and_does_not_print_it(tmp_path, monkeypatch, capsys):
    marker = "synthetic-cli-model-secret"
    model, operation = str(uuid4()), str(uuid4())
    config = tmp_path / "model.json"
    config.write_text(
        json.dumps(
            {
                "name": "private",
                "endpoint_url": "https://model.test/v1/chat/completions",
                "auth_kind": "bearer",
                "upstream_model": "private",
                "capabilities": ["chat"],
                "context_length": 8192,
                "max_output_tokens": 128,
            }
        )
    )
    monkeypatch.setenv("SELDON_MODEL_API_KEY", marker)
    calls = []

    def handler(request):
        calls.append(request)
        if request.method == "GET" and request.url.path.endswith("custom-models"):
            return httpx.Response(200, json=[{"offering_revision_id": model, "enabled": False}])
        if request.method == "POST" and request.url.path.endswith("custom-models"):
            assert json.loads(request.content)["api_key"] == marker
            return httpx.Response(201, json={"offering_revision_id": model, "enabled": False})
        if request.url.path.endswith("/test"):
            return httpx.Response(202, json={"id": operation, "state": "pending"})
        if "/operations/" in request.url.path:
            return httpx.Response(200, json={"id": operation, "state": "succeeded"})
        assert request.method == "PATCH" and json.loads(request.content) == {"enabled": True}
        return httpx.Response(200, json={"offering_revision_id": model, "enabled": True})

    session = Session(handler)
    assert main(["models", "register", "--config", str(config)], login=session) == 0
    assert main(["models", "test", model, "--wait"], login=session) == 0
    assert all(request.method != "PATCH" for request in calls)
    assert main(["models", "enable", model], login=session) == 0
    assert main(["models", "list"], login=session) == 0
    assert marker not in capsys.readouterr().out


def test_inline_credentials_and_missing_environment_key_fail_before_network(tmp_path, capsys):
    session = Session(lambda _: (_ for _ in ()).throw(AssertionError("no network")))
    config = tmp_path / "model.json"
    config.write_text(json.dumps({"auth_kind": "bearer", "api_key": "must-not-print"}))
    assert main(["models", "register", "--config", str(config)], login=session) == 2
    assert "must-not-print" not in capsys.readouterr().err
