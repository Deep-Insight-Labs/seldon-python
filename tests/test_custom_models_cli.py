import json
from uuid import uuid4

import httpx
from test_cli import Session

from seldon_sdk.cli import main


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
