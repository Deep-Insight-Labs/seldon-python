"""Lock entries preserve registration metadata and remain stable across repeated sync."""

import json
from datetime import datetime
from importlib.resources import files
from uuid import uuid4

from seldon_sdk.lockfile import read, set_entry


def test_registration_time_is_stable_and_legacy_entries_remain_readable(tmp_path):
    path = tmp_path / "seldon.lock.json"
    entry = {"function_id": str(uuid4()), "contract_digest": "a" * 64}
    path.write_text(json.dumps({"version": "seldon-lock-v1", "functions": {"legacy": entry}}))
    assert read(path)["functions"]["legacy"] == entry
    set_entry(path, "new", entry)
    registered = read(path)["functions"]["new"]["registered_at"]
    assert datetime.fromisoformat(registered).utcoffset() is not None
    before = path.read_bytes()
    set_entry(path, "new", entry)
    assert path.read_bytes() == before
    schema = json.loads(files("seldon_sdk").joinpath("schemas/seldon-lock-v1.json").read_text())
    assert schema["properties"]["version"]["const"] == "seldon-lock-v1"
    assert (
        "registered_at" in schema["properties"]["functions"]["additionalProperties"]["properties"]
    )


def test_lockfile_rejects_invalid_metadata(tmp_path):
    import pytest

    from seldon_sdk.errors import SeldonConfigError

    path = tmp_path / "seldon.lock.json"
    entry = {"function_id": str(uuid4()), "contract_digest": "a" * 64}
    for extra in (
        {"registered_at": "2026-11-25"},
        {"parts": {"/model": "bad"}},
        {"token": "secret"},
    ):
        path.write_text(
            json.dumps({"version": "seldon-lock-v1", "functions": {"x": {**entry, **extra}}})
        )
        with pytest.raises(SeldonConfigError, match="invalid_lockfile"):
            read(path)


def test_invalid_lockfile_names_its_path(tmp_path, monkeypatch, capsys):
    # AC-L4: the error identifies which lockfile to fix.
    import pytest

    from seldon_sdk.cli import main
    from seldon_sdk.errors import SeldonConfigError
    from seldon_sdk.lockfile import read

    path = tmp_path / "seldon.lock.json"
    path.write_text("{not json")
    with pytest.raises(SeldonConfigError) as caught:
        read(path)
    assert caught.value.code == "invalid_lockfile"
    assert caught.value.param == str(path)
    import sys
    from pathlib import Path

    source = Path(__file__).parent / "fixtures/operation.py"
    (tmp_path / "lock_operation.py").write_text(source.read_text())
    monkeypatch.syspath_prepend(str(tmp_path))
    sys.modules.pop("lock_operation", None)
    monkeypatch.setenv("SELDON_LOCKFILE", str(path))
    identity = "00000000-0000-4000-8000-000000000001"
    command = ["lock", "set", "example:classify", identity, "--module", "lock_operation"]
    assert main(command) == 2
    assert str(path) in capsys.readouterr().err
