"""Resume only the selected operation at its previously associated installation."""

import json
from uuid import uuid4

import httpx
import pytest

from seldon_sdk.cli import main
from seldon_sdk.errors import SeldonAuthError, SeldonContractError
from seldon_sdk.files import Association, digest
from seldon_sdk.management import Management


@pytest.fixture
def operation(tmp_path):
    source = tmp_path / "source.json"
    value = {"model": "example/model", "messages": [{"role": "user", "content": "synthetic"}]}
    source.write_text(json.dumps(value))
    state = {
        "function_id": str(uuid4()),
        "workspace_id": str(uuid4()),
        "base_url": "https://installation.test",
        "revision": 4,
        "source_file": str(source),
        "source_digest": digest(value),
        "run_id": str(uuid4()),
    }
    association = Association(tmp_path / "operation.json")
    association.save(state)
    return source, state, association


class Session:
    def __init__(self, handler, origin="https://installation.test"):
        self.origin = origin
        self.http = httpx.Client(transport=httpx.MockTransport(handler))
        self.token_reads = 0

    def access_token(self):
        self.token_reads += 1
        return "synthetic-token"


@pytest.mark.parametrize("changed", [False, True])
def test_repeated_cli_import_uses_associated_identity(operation, capsys, changed):
    source, state, association = operation
    if changed:
        source.write_text(source.read_text().replace("synthetic", "changed synthetic"))
    calls = []

    def handler(request):
        calls.append(request)
        assert request.url.path.endswith(state["function_id"])
        if request.method == "PATCH":
            assert json.loads(request.content)["expected_revision"] == state["revision"]
        return httpx.Response(200, json={"id": state["function_id"], **state})

    args = ["--association", str(association.path), "import", "--source", str(source)]
    assert main(args, login=Session(handler)) == 0
    result = json.loads(capsys.readouterr().out)
    assert result["function_id"] == state["function_id"]
    assert [call.method for call in calls] == (["GET", "PATCH"] if changed else ["GET"])
    if not changed:
        assert association.read()["run_id"] == state["run_id"]


@pytest.mark.parametrize("operation_name", ["import", "detail", "cancel"])
def test_installation_switch_refused_before_auth_or_network(operation, operation_name):
    source, state, association = operation
    previous = association.path.read_bytes()
    session = Session(lambda _: pytest.fail("cross-installation request"), "https://other.test")
    api = Management(session, association=association.path)
    with pytest.raises(SeldonAuthError, match="association_host_mismatch"):
        if operation_name == "import":
            api.import_source(source)
        elif operation_name == "detail":
            api.detail(state["function_id"])
        else:
            api.cancel(state["function_id"], state["run_id"])
    assert session.token_reads == 0
    assert association.path.read_bytes() == previous


@pytest.mark.parametrize("mismatch", ["workspace", "revision"])
def test_resume_checks_authoritative_identity_before_upload(operation, mismatch):
    source, state, association = operation
    calls = []

    def handler(request):
        calls.append(request.method)
        detail = {"id": state["function_id"], **state}
        detail["workspace_id" if mismatch == "workspace" else "revision"] = (
            str(uuid4()) if mismatch == "workspace" else state["revision"] + 1
        )
        return httpx.Response(200, json=detail)

    api = Management(Session(handler), association=association.path)
    with pytest.raises(
        (SeldonAuthError, SeldonContractError),
        match="association_.*mismatch|association_revision_changed",
    ):
        api.import_source(source)
    assert calls == ["GET"]


def test_different_source_requires_separate_or_explicit_association(operation):
    source, _, association = operation
    other = source.with_name("second-operation.json")
    other.write_text(source.read_text())
    api = Management(
        Session(lambda _: pytest.fail("unexpected request")), association=association.path
    )
    with pytest.raises(SeldonContractError, match="association_source_mismatch"):
        api.import_source(other)


def test_offline_preparation_can_preview_another_installation(operation):
    source, _, association = operation
    session = Session(lambda _: pytest.fail("offline request"), "https://other.test")
    result = Management(session, association=association.path).import_source(source, offline=True)
    assert result["destination"].startswith("https://other.test/")
    assert session.token_reads == 0


def test_equivalent_origin_resumes_same_association(operation):
    source, state, association = operation
    state["base_url"] = "https://INSTALLATION.test:443/"
    association.save(state)
    session = Session(
        lambda request: httpx.Response(200, json={"id": state["function_id"], **state})
    )
    result = Management(session, association=association.path).import_source(source)
    assert result["status"] == "unchanged"


def test_unknown_create_does_not_resume_an_older_associated_function(operation):
    source, _, association = operation
    association.update(pending_create=True)
    api = Management(
        Session(lambda _: pytest.fail("uncertain create retried")), association=association.path
    )
    with pytest.raises(SeldonContractError, match="uncertain_create_reconcile_function_list"):
        api.import_source(source)


def test_explicit_function_reconciles_new_revision(operation):
    source, state, association = operation
    source.write_text(source.read_text().replace("synthetic", "new synthetic"))
    methods = []

    def handler(request):
        methods.append(request.method)
        if request.method == "PATCH":
            assert json.loads(request.content)["expected_revision"] == state["revision"] + 1
        return httpx.Response(
            200, json={"id": state["function_id"], **state, "revision": state["revision"] + 1}
        )

    api = Management(Session(handler), association=association.path)
    assert api.import_source(source, function=state["function_id"])["status"] == "imported"
    assert methods == ["GET", "PATCH"]


def test_reference_selection_needs_explicit_binding_or_new_association(operation):
    """A reference-serving selection is real state, not a prior source import."""
    source, _, imported_association = operation
    selection = source.with_name("reference-selection.json")
    reference_id, imported_id, workspace, revision = (str(uuid4()) for _ in range(4))
    calls = []

    def handler(request):
        calls.append((request.method, request.url.path))
        if request.url.path.endswith("/reference-readiness"):
            return httpx.Response(200, json={"status": "unknown"})
        if request.url.path.endswith("/serve-reference"):
            return httpx.Response(200, json={"revision_id": revision, "run_id": str(uuid4())})
        identity = imported_id if request.method == "POST" else request.url.path.split("/")[-1]
        return httpx.Response(
            200,
            json={
                "id": identity,
                "workspace_id": workspace,
                "revision": 1,
                "active_revision": revision,
            },
        )

    session = Session(handler)
    api = Management(session, association=selection)
    api.serve_reference(reference_id, interactive=True, confirm=lambda _: True)
    state = Association(selection).read()
    assert state["function_id"] == reference_id and "source_file" not in state
    before = selection.read_bytes()
    calls.clear()
    token_reads = session.token_reads
    with pytest.raises(SeldonContractError, match="association_source_unbound"):
        api.import_source(source)
    assert calls == [] and session.token_reads == token_reads
    assert selection.read_bytes() == before

    new_association = imported_association.path.with_name("comparison.json")
    comparison = Management(session, association=new_association)
    result = comparison.import_source(source)
    assert result["function_id"] == imported_id != reference_id
    assert comparison.import_source(source)["status"] == "unchanged"
    assert [method for method, _ in calls] == ["POST", "GET"]
    assert selection.read_bytes() == before
