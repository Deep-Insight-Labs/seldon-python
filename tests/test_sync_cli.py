"""`seldon sync` (SDK plan AC-R6b.4 and AC-R6b.5; review gap closure E8)."""

import json
import sys
from pathlib import Path

import httpx

from seldon_sdk.cli import main
from seldon_sdk.errors import SeldonAuthError

FUNCTION = "00000000-0000-4000-8000-000000000001"
SECOND = """

@seldon.function(
    model="example/model",
    prompt="Summarize {document}",
    name="example:summarize",
    example={"document": "A synthetic sample"},
)
def summarize(document: str) -> Classification: ...
"""


def module(tmp_path, monkeypatch, *, extra=""):
    source = (Path(__file__).parent / "fixtures/operation.py").read_text()
    (tmp_path / "sync_operation.py").write_text(source + extra)
    monkeypatch.syspath_prepend(str(tmp_path))
    monkeypatch.setenv("SELDON_LOCKFILE", str(tmp_path / "seldon.lock.json"))
    sys.modules.pop("sync_operation", None)
    return "sync_operation"


class Session:
    origin = "https://service.test"

    def __init__(self, handler, *, logged_in=True):
        self.http = httpx.Client(transport=httpx.MockTransport(handler))
        self.logged_in = logged_in

    def access_token(self):
        if not self.logged_in:
            raise SeldonAuthError("login_required")
        return "secret-access"


def test_sync_checks_capabilities_first_and_locks_only_successful_items(
    tmp_path, monkeypatch, capsys
):
    name = module(tmp_path, monkeypatch, extra=SECOND)
    sent = []

    def handler(request):
        sent.append((request.method, request.url.path))
        if request.url.path.endswith("/sdk-capabilities"):
            return httpx.Response(
                200, json={"contract_versions": ["seldon-sdk-contract-v1"], "digest_routing": True}
            )
        keys = [item["key"] for item in json.loads(request.content)["contracts"]]
        assert sorted(keys) == ["example:classify", "example:summarize"]
        return httpx.Response(
            200,
            json={
                "items": [
                    {"key": "example:classify", "function_id": FUNCTION, "status": "created"},
                    {"key": "example:summarize", "error": "contract_digest_mismatch"},
                ]
            },
        )

    assert main(["sync", name, "--json"], login=Session(handler)) == 1
    assert [path.rsplit("/", 1)[1] for _, path in sent] == ["sdk-capabilities", "sdk-sync"]
    rows = json.loads(capsys.readouterr().out)["items"]
    assert [row["key"] for row in rows] == ["example:classify", "example:summarize"]
    lock = json.loads((tmp_path / "seldon.lock.json").read_text())["functions"]
    assert set(lock) == {"example:classify"}
    assert lock["example:classify"]["function_id"] == FUNCTION


def test_unsupported_contract_version_exits_2_without_a_sync_request(tmp_path, monkeypatch, capsys):
    name = module(tmp_path, monkeypatch)
    sent = []

    def handler(request):
        sent.append(request.url.path)
        return httpx.Response(200, json={"contract_versions": ["seldon-sdk-contract-v2"]})

    assert main(["sync", name], login=Session(handler)) == 2
    assert [path.rsplit("/", 1)[1] for path in sent] == ["sdk-capabilities"]
    assert "sdk_contract_version_unsupported" in capsys.readouterr().err
    assert not (tmp_path / "seldon.lock.json").exists()


def test_sync_without_login_exits_2_with_no_request_and_ignores_api_keys(
    tmp_path, monkeypatch, capsys
):
    name = module(tmp_path, monkeypatch)
    monkeypatch.setenv("SELDON_API_KEY", "inference-key")
    monkeypatch.setenv("SELDON_MANAGEMENT_KEY", "management-key")
    sent = []

    def handler(request):
        sent.append(request)
        return httpx.Response(500)

    assert main(["sync", name], login=Session(handler, logged_in=False)) == 2
    assert sent == []
    error = capsys.readouterr().err
    assert "login_required" in error
    assert "seldon login" in error and "seldon export" in error
