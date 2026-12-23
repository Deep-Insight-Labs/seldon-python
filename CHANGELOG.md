# Changelog

## Unreleased
## 0.1.0.dev4 — 2026-12-23
- `test_export_lock_offline_check` passes `--offline`, so a real keychain login on a
  developer machine no longer turns it into a server call. The README now says that
  `check` also consults the server when logged in.
- Live `seldon login` against the hosted service was exercised with the built-in
  client before release: device approval, keychain persistence and an authenticated
  management call through the router.
- Set the built-in hosted CLI client to the published "Seldon CLI" WorkOS application
  (`client_01MAH50R5KCF4S096WQDWYM7NZ`), so `seldon login` works against the hosted
  service without configuration.
- The DCO check exempts bot accounts such as Dependabot, which sign off with a
  different email from their commit email.
- Pull requests run a DCO check: every commit needs a `Signed-off-by` trailer
  matching its author (`git commit -s`), as `CONTRIBUTING.md` asks.

- Workflows reference every third-party action by full commit SHA, with the
  version as a trailing comment, instead of a movable tag or branch such as `@v4`
  or `@release/v1`. A moved or compromised tag can no longer change the code that
  runs in CI or publishes to PyPI. `.github/dependabot.yml` opens one grouped
  monthly pull request to update the pins.
- The private-content denylist test stored its markers in plain text, so the file
  meant to keep internal identifiers out of this public repository published them.
  `tests/public_content_denylist.sha256` now holds only sha256 digests of each
  marker's lowercase alphanumeric tokens, which also catches case, hyphen and path
  variants. The test now also rejects the server repository's package path.
- `conformance/SOURCE` names its origin without the server repository's layout.
- The internal development work log moved out of this repository; `CHANGELOG.md`
  records released behavior.
- Rewrite the README for new users:
  - it explains what the SDK is for and how it relates to the hosted service and the
    open-source compiler;
  - it starts with account setup and a typed Function call;
  - it drops per-release history;
  - the stale link to runtime `0.1.1.dev0` and the statement that this branch publishes
    no package are removed;
  - it explains the CLI login and the built-in hosted client identifier.
- `seldon login` uses a built-in public client identifier for the hosted origin, so it
  needs no configuration. The identifier belongs to a dedicated CLI application that
  only uses the device flow. It is not a secret, because the CLI has no client secret.
  `SELDON_WORKOS_CLIENT_ID` still overrides it. Other origins never inherit it.
- Move management details to `docs/management.md`, installation-token and custom-model
  usage to `docs/private-installations.md`, and release steps to `docs/releasing.md`.
- Add `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, issue templates and a
  pull request template. Package behavior is unchanged.
- `.gitignore` also excludes `*.pem` and `*.key` files.
- Package behavior is unchanged.

## 0.1.0.dev3 — Clearer sync guidance and lockfile errors (2026-12-09)

- `seldon sync` without a login session now explains the two supported paths:
  run `seldon login`, or use `seldon export` with the dashboard Import tab. It
  still sends no request and never uses `SELDON_API_KEY` or a management key.
- `invalid_lockfile` carries the lockfile path in `param`, and the CLI prints it.
- Release tags must be on `main`: the release workflow refuses a tag whose commit
  `main` does not contain.
- Tests now cover `seldon sync` ordering, exit codes and lock writes, the
  reference-host key rule, ten previously untested contract error codes and stub
  `side_effect`.

## 0.1.0.dev2 — Authenticate against a private installation (2026-12-07)

- Add explicit installation authentication alongside hosted WorkOS login. Read
  operator tokens from the environment, an owner-only POSIX key file, or the
  secure keychain; isolate credentials by mode, customer origin and profile.
- Validate opaque tokens through the installation session API on each access,
  refuse serving keys and credential redirects, and keep dependency failures
  opaque. Logout clears local keychain entries; administrator revocation remains
  a separate installation operation.
- Preserve hosted login and management operation identities.
- Add explicit immutable-revision invocation with resumable command IDs.
- Add installation model list/register/test/enable/disable/revoke commands. Keep
  model keys in environment input and model metadata in JSON; registration and
  probes never enable models automatically.
- Fix mounted-credential registration: send the server's `mounted_secret` field
  without reading an environment key. The earlier `secret_ref` spelling was
  rejected by the server and is now rejected locally before any request.
- Add `optimize --customer-config` for immutable model references and explicit
  compile/serving resource limits. Keep prepare/quote authorization, require
  `--yes`, preserve the input contract digest on replay and refuse changed limits
  without a new run. Hosted `--cap` remains required for hosted runs.
- Fix strict type-check failures in CLI model commands and installation token
  resolution found before release; behavior is unchanged.

### Preserve operation identity across preparation

- Repeated source import now resumes the associated Function instead of creating
  another one. Check authoritative workspace/draft revision before updates and
  preserve saved run references when source is unchanged.
- Reject installation switches before authentication or HTTP, including direct
  cancellation requests. Canonicalize equivalent origin spellings; noncanonical
  saved login profiles may require reauthentication.
- Keep different operations in separate associations unless a Function is selected
  explicitly. Unknown create outcomes still require explicit reconciliation.
- Distinguish a reference-serving Function selection from a source-file binding;
  first import after that selection requires explicit binding or a new association.
- Add CLI request-boundary regressions and fresh installed-wheel process checks.

## 0.1.0.dev1 — Complete SDK evidence and runtime contracts (2026-11-25)

- Fix pre-run evidence import failing for SDK-owned Functions: use the server
  evaluation-only update, preserving declaration identity and the active alias.
- Accept exported SDK sources and evaluation definitions without changing defaults
  or behavior digests.
- Preserve safe error locations/execution IDs and call the metadata hook exactly
  once, including input/configuration failures, local execution and stubs.
- Complete strict source typing and CI checks, lockfile schema/timestamps, public
  conformance provenance and invalid vectors. Add retry/concurrency/privacy and
  installed-artifact regression coverage. TestPyPI installation and PyPI publication
  passed; public distributions match the checked CI artifacts.
- Server-first dependency: deploy the matching Seldon server with SDK evaluation
  registration and `PATCH /v1/seldon/functions/{id}/draft-evaluation` before
  using this preview. The hosted service deployed first. The earlier
  `0.1.0.dev0` remains published.

## 0.1.0.dev0 — local preview

- Add one shared CLI for explicit offline sources, WorkOS user sessions, durable
  operation associations, bounded optimization and historical report inspection.
- Keep unknown create outcomes unretried; preserve command IDs across uncertain
  prepare/evidence responses. Preserve rotated refresh tokens when the downstream
  API is temporarily unavailable.
- Add optional typed contracts, reference fallback, isolated stubs, export/lock/sync,
  digest-only drift inspection and AST discovery.
- Package the selected-operation skill and a thin local Runner integration. Reuse
  the existing runtime for eligibility, conformance, active refresh and telemetry;
  this package contains no compiler or model executor.
- Use argparse, httpx and Pydantic instead of adding a parallel CLI/auth/agent
  framework. Structured output uses the constant schema name `output` so renaming
  a function cannot alter its behavior digest.

- Resolve Function keys from the nearest explicit lockfile for every targeted CLI
  command, rejecting malformed recursive mappings. Preserve authoritative selected
  contract/run diagnostics in reports and source-import results. Offline source
  previews identify the upload destination. Verify license and contents on built
  wheel/sdist artifacts.
