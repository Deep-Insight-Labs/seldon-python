"""Explicit customer installation login, independent of WorkOS device/refresh grants."""

from __future__ import annotations

import hashlib
import os
import re
import stat
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx

from .auth import DEFAULT_BASE_URL, CredentialStore, Keychain, base_url
from .errors import SeldonAuthError, SeldonConfigError
from .files import atomic_json, read_json


class InstallationLogin:
    def __init__(
        self,
        origin: str,
        *,
        profile: str = "default",
        token_env: str = "SELDON_INSTALLATION_TOKEN",
        token_file: str | Path | None = None,
        store: CredentialStore | None = None,
        config_dir: str | Path | None = None,
        http: httpx.Client | None = None,
    ) -> None:
        self.origin = base_url(origin)
        if self.origin == DEFAULT_BASE_URL:
            raise SeldonConfigError("installation_origin_required")
        if not profile or len(profile) > 80:
            raise SeldonConfigError("invalid_profile")
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", token_env):
            raise SeldonConfigError("installation_token_env_invalid")
        self.profile, self.token_env = profile, token_env
        self.token_file = Path(token_file) if token_file else None
        self.store = store if store is not None else Keychain()
        self.config_dir = Path(
            config_dir or os.environ.get("SELDON_CONFIG_HOME") or Path.home() / ".config/seldon"
        )
        self.key = hashlib.sha256(
            ("installation\n" + profile + "\n" + self.origin).encode()
        ).hexdigest()
        self.http = http or httpx.Client(timeout=30, follow_redirects=False)

    def has_credentials(self) -> bool:
        return bool(os.environ.get(self.token_env) or self.token_file or self.store.get(self.key))

    def _token(self) -> str:
        environment = os.environ.get(self.token_env)
        if environment and self.token_file:
            raise SeldonConfigError("installation_token_sources_conflict")
        token: str | None
        if self.token_file:
            token = self._file_token()
        else:
            token = environment or self.store.get(self.key)
        if not token:
            raise SeldonAuthError("login_required")
        if not re.fullmatch(r"sht_[A-Za-z0-9_.-]{1,512}", token):
            raise SeldonAuthError("installation_token_rejected")
        return token

    def _file_token(self) -> str:
        # POSIX descriptor checks prevent symlink/permission races. Platforms without
        # this contract use environment input or the existing secure keychain.
        if not hasattr(os, "O_NOFOLLOW") or not hasattr(os, "getuid"):
            raise SeldonConfigError("installation_token_file_unsafe")
        assert self.token_file is not None
        try:
            descriptor = os.open(self.token_file, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
            with os.fdopen(descriptor, "rb") as stream:
                metadata = os.fstat(stream.fileno())
                if (
                    not stat.S_ISREG(metadata.st_mode)
                    or metadata.st_mode & 0o077
                    or metadata.st_uid != os.getuid()
                ):
                    raise SeldonConfigError("installation_token_file_unsafe")
                raw = stream.read(1025)
                if len(raw) > 1024:
                    raise SeldonConfigError("installation_token_file_unsafe")
                return raw.decode("ascii").strip()
        except (OSError, UnicodeError):
            raise SeldonConfigError("installation_token_file_unsafe") from None

    def _verify(self, token: str) -> dict[str, Any]:
        try:
            response = self.http.get(
                self.origin + "/v1/seldon/installation/session",
                headers={"Authorization": "Bearer " + token},
                timeout=30,
                follow_redirects=False,
            )
        except httpx.HTTPError:
            raise SeldonAuthError("authentication_unavailable") from None
        if response.status_code in (401, 403):
            raise SeldonAuthError("installation_token_rejected")
        if response.status_code != 200:
            raise SeldonAuthError("authentication_unavailable")
        try:
            value = response.json()
        except ValueError:
            raise SeldonAuthError("authentication_unavailable") from None
        if (
            not isinstance(value, dict)
            or value.get("deployment_profile") != "self_hosted"
            or value.get("role") != "owner"
            or not isinstance(value.get("operator_id"), str)
            or not value["operator_id"]
            or not isinstance(value.get("workspace_id"), str)
            or not value["workspace_id"]
        ):
            raise SeldonAuthError("authentication_unavailable")
        return {
            "user_id": value["operator_id"],
            "workspace": value["workspace_id"],
            "role": "owner",
            "base_url": self.origin,
            "profile": self.profile,
            "auth_method": "installation_token",
        }

    def access_token(self) -> str:
        token = self._token()
        self._verify(token)
        return token

    def identity(self, *, refresh: bool = True) -> dict[str, Any]:
        # Opaque tokens have no locally trusted expiry or workspace claims.
        return self._verify(self._token())

    def login(self, display: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
        token = self._token()
        identity = self._verify(token)
        persisted = self.store.set(self.key, token)
        if persisted:
            path = self.config_dir / "installation-profiles.json"
            profiles = read_json(path) if path.exists() else {}
            profiles[self.key] = {"base_url": self.origin, "profile": self.profile}
            atomic_json(path, profiles)
        return {**identity, "persisted": persisted}

    def logout(self) -> dict[str, Any]:
        self.store.delete(self.key)
        return {
            "local_credentials_deleted": True,
            "remote_logout": "operator_revocation_required",
            "external_credential_present": bool(os.environ.get(self.token_env) or self.token_file),
        }

    def logout_all(self) -> list[dict[str, Any]]:
        path = self.config_dir / "installation-profiles.json"
        profiles = read_json(path) if path.exists() else {}
        results = []
        for profile in profiles.values():
            other = InstallationLogin(
                profile["base_url"],
                profile=profile["profile"],
                store=self.store,
                config_dir=self.config_dir,
                http=self.http,
            )
            results.append(other.logout())
        atomic_json(path, {})
        return results
