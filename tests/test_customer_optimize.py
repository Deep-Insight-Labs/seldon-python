import json
from copy import deepcopy
from uuid import uuid4

import httpx
from test_cli import Session

from seldon_sdk.cli import main


def test_customer_resource_authorization_and_replay_use_one_durable_run(tmp_path, capsys):
    function_id, run_id, workspace_id, offering = [str(uuid4()) for _ in range(4)]
    customer = {
        "bindings": {"original": offering},
        "roles": {"candidates": ["original"]},
        "limits": {
            "max_calls": 100,
            "max_output_tokens": 10000,
            "max_seconds": 60,
            "max_concurrency": 2,
        },
        "serving_limits": {
            "max_calls": 10,
            "max_output_tokens": 1000,
            "max_seconds": 30,
            "max_concurrency": 1,
        },
    }
    path = tmp_path / "customer.json"
    path.write_text(json.dumps(customer))
    detail = {"id": function_id, "workspace_id": workspace_id, "revision": 3, "runs": []}
    requests = []

    def handler(request):
        requests.append(request)
        if request.method == "POST" and request.url.path.endswith("/runs"):
            assert not detail["runs"], "creating a second run would reset cumulative limits"
            body = json.loads(request.content)
            assert "cap_usd" not in body
            assert body["customer"] == customer
            detail["runs"] = [
                {
                    "id": run_id,
                    "command_id": body["command_id"],
                    "cap": "0",
                    "state": "awaiting_review",
                    "quote": {"id": "quote-distinct-id", "feasible": True},
                    "customer": customer,
                }
            ]
        elif request.method == "POST" and request.url.path.endswith("/optimize"):
            assert detail["runs"][0]["state"] == "awaiting_review"
            assert json.loads(request.content)["quote_id"] == "quote-distinct-id"
            detail["runs"][0]["state"] = "completed"
        return httpx.Response(200, json=deepcopy(detail))

    args = [
        "--association",
        str(tmp_path / "operation.json"),
        "optimize",
        function_id,
        "--customer-config",
        str(path),
    ]
    session = Session(handler)
    assert main(args, login=session) == 3
    assert all(request.method == "GET" for request in requests)
    assert main([*args, "--yes"], login=session) == 0
    assert main([*args, "--yes"], login=session) == 0
    assert len([request for request in requests if request.method == "POST"]) == 2
    customer["limits"]["max_calls"] = 101
    path.write_text(json.dumps(customer))
    assert main([*args, "--yes"], login=session) == 2
    assert "customer_limits_changed_requires_new_run" in capsys.readouterr().err
    assert len([request for request in requests if request.method == "POST"]) == 2


def test_hosted_still_requires_cap_and_customer_json_cannot_carry_credentials(tmp_path, capsys):
    session = Session(lambda _: (_ for _ in ()).throw(AssertionError("no network")))
    identity = str(uuid4())
    assert main(["optimize", identity, "--yes"], login=session) == 2
    assert "invalid_cap" in capsys.readouterr().err
    path = tmp_path / "unsafe.json"
    path.write_text(json.dumps({"api_key": "secret-must-not-leak"}))
    assert main(["optimize", identity, "--customer-config", str(path), "--yes"], login=session) == 2
    output = capsys.readouterr().err
    assert "customer_config_invalid" in output
    assert "secret-must-not-leak" not in output


def test_invoke_uses_explicit_immutable_revision_and_saved_inputs(tmp_path, capsys):
    function, revision = str(uuid4()), str(uuid4())
    inputs = tmp_path / "inputs.json"
    inputs.write_text(json.dumps({"text": "private input"}))

    def handler(request):
        assert request.method == "POST"
        assert request.url.path == f"/v1/seldon/functions/{function}/try"
        body = json.loads(request.content)
        assert body["revision_id"] == revision and body["inputs"] == {"text": "private input"}
        assert body["execution_target"] == "replacement" and body["command_id"]
        return httpx.Response(200, json={"choices": [{"message": {"content": "ok"}}]})

    assert (
        main(
            ["invoke", function, "--revision", revision, "--input", str(inputs)],
            login=Session(handler),
        )
        == 0
    )
    assert "ok" in capsys.readouterr().out
