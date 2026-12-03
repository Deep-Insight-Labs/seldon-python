"""Installation model administration with environment keys or mounted references."""

from __future__ import annotations

import os
import re
import time
from argparse import Namespace
from typing import Any

from .errors import SeldonConfigError, SeldonError
from .files import read_json, resolve_function
from .management import Management

PATH = "/v1/seldon/byok/custom-models"


def execute(api: Management, args: Namespace) -> Any:
    action = args.model_command
    if action == "list":
        return api.request("GET", PATH, collection=True)
    if action == "register":
        config = read_json(args.config)
        allowed = {
            "name",
            "endpoint_url",
            "auth_kind",
            "upstream_model",
            "capabilities",
            "context_length",
            "max_output_tokens",
            "prices",
            "mounted_secret",
        }
        if not isinstance(config, dict) or set(config) - allowed:
            raise SeldonConfigError("model_config_invalid")
        body = dict(config)
        if body.get("auth_kind") != "none" and not body.get("mounted_secret"):
            if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", args.api_key_env):
                raise SeldonConfigError("model_key_environment_invalid")
            key = os.environ.get(args.api_key_env)
            if not key:
                raise SeldonConfigError("model_key_environment_required")
            body["api_key"] = key
        return api.request("POST", PATH, body)
    identity = resolve_function(args.model)
    path = PATH + "/" + identity
    if action in ("enable", "disable"):
        return api.request("PATCH", path, {"enabled": action == "enable"})
    if action == "revoke":
        if not args.yes:
            raise SeldonConfigError("model_revocation_confirmation_required")
        api.request("DELETE", path)
        return {"offering_revision_id": identity, "revoked": True}
    operation = api.request("POST", path + "/test")
    if not args.wait:
        return operation
    deadline = time.monotonic() + 120
    while operation["state"] in {"pending", "running"}:
        if time.monotonic() >= deadline:
            raise SeldonError("model_test_still_running_refresh_status")
        time.sleep(1)
        operation = api.request("GET", "/v1/seldon/byok/operations/" + str(operation["id"]))
    if operation["state"] != "succeeded":
        raise SeldonError("model_test_failed")
    return operation
