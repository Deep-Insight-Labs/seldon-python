# Changelog

## Unreleased — Preserve operation identity across preparation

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
