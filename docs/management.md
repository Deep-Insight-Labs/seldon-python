# Managing Functions

This guide expands on the management commands in the [README](../README.md).

## Sessions and credentials

`seldon login` opens a browser sign-in for your Seldon account.

- **Where tokens live.** The refresh token is stored in the operating system's secure
  keychain: macOS Keychain, Windows Credential Locker or Linux Secret Service. Access
  tokens stay in memory. No client secret is needed.
- **No keychain.** Without a supported keychain, the login lasts for the session only,
  and the result reports `persisted: false`.
- **Origin and profile.** Credentials are bound to an origin and a profile.
  `--base-url` selects an HTTPS origin; plain HTTP is accepted only for localhost
  tests. `--profile` keeps separate logins.
- **Logout.** `seldon logout` clears local credentials and opens the provider's
  session-logout page. Its output says whether the browser logout is still pending or
  local deletion is confirmed. `seldon logout --all-profiles` clears every recorded
  profile.
- **Separate credentials.** `SELDON_API_KEY` is for calling Functions only and never
  grants management access.

## The local association file

`seldon import --source operation.json` creates a Function and records the link in
`.seldon/operation.json`. The file stores identifiers, digests and local paths, never
prompts, examples or credentials. Add it to `.gitignore`.

- **Re-importing.** Running `import` again with the same source resumes the same
  Function. The CLI checks the workspace and draft revision before uploading.
  Unchanged content keeps the saved run and evidence references.
- **Server changes.** If the server's revision changed, inspect the Function and then
  reconcile explicitly with
  `import --function FUNCTION_UUID --source operation.json`.
- **More than one operation.** A different source file needs its own `--association`
  path, unless you select the existing Function with `--function`.
- **Unknown create result.** If a create request has an unknown outcome, it is not
  retried. Check `seldon status`, then reconcile with `import --function FUNCTION_UUID`.
- **Unbound selection.** Commands such as `serve-reference` can select a Function
  without binding a source file. A later implicit import then reports
  `association_source_unbound`: pass `--function` if the source belongs to that
  Function, or a new `--association` for a separate operation.
- **Origin binding.** An association is bound to its origin. Changing `--base-url` is
  refused before any credential access or network call; use a new association.
  Offline import can still preview another destination. Origins are normalized
  (hostname case, default port, trailing slash), so a profile saved under a
  non-canonical spelling may need a new login.

## Running and resuming an optimization

```sh
seldon optimize FUNCTION_UUID --cap 2.00 --yes --wait
```

- **What `--yes` authorizes.** It authorizes the stated cap, which covers all held and
  settled work in the run. Authorization is never inferred from a login or a previous
  run.
- **Retries are safe.** Before creating a run, the CLI saves a command ID, and it
  reconciles retries through the run ID the server returns.
- **Interruptions.** Interrupting `--wait` doesn't cancel the run; rerun the command
  to resume following it. Use `seldon cancel FUNCTION_UUID --run RUN_UUID` to cancel.
- **New runs.** `--new-run` starts a separate run with its own budget. To recheck an
  active Function against an earlier baseline, pass `--source-run RUN_UUID`.
- **Results and revisions.** `seldon report` shows the saved run, or the one you
  select, not whichever run is newest. Editing the source or the imported evidence
  invalidates a saved recommendation.
- **Choosing an alternative.** `seldon activate FUNCTION --alternative N` picks the
  Nth item (1-based) of the run's report. It prints the immutable revision, then asks
  for the same confirmation as `--revision`.
- **Managed fallback.** If the server requires consent to use managed funding for a
  revision, `publish` or `activate --approve-managed-fallback` carries that consent in
  the confirmation.

## Evaluation evidence

`seldon examples import FUNCTION_UUID --file examples.jsonl --replace` validates every
row before submitting, and requires `--replace`.

- **Before a run exists**, it updates only the draft evaluation. The SDK contract,
  source digest and active alias are left alone.
- **Server checks.** The server checks the draft revision, your owner or admin role,
  the input and output schemas, and duplicate rows. Re-sending unchanged content
  creates no new revision.
- **After preparation**, the run's own evaluation command is used instead.

A single exported `kind: sdk` source can also carry an `evaluation` definition:
instructions, checks or a metric, and examples. Evaluation sits outside the declared
behavior digest, so re-syncing an unchanged declaration keeps separately imported
evidence.

## Serving the original request first

To route traffic through Seldon before optimizing anything:

1. Check readiness with `seldon reference-readiness FUNCTION_UUID`.
2. Confirm `seldon serve-reference FUNCTION_UUID`.

- **Scope.** Readiness is scoped to that Function, and unknown evidence recommends
  comparing first. This serves the original request without starting an optimization.
- **Billing.** Inference is billed as usual.
- **Deadline risk.** A known deadline risk also requires `--acknowledge-deadline-risk`.
