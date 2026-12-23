# Contributing to the Seldon Python SDK

Thanks for helping. Bug reports, documentation fixes and code are all welcome.

## Ways to help

- **Report a bug.** Open an issue with the command or code you ran, the error and any
  `correlation_id`, the SDK version (`seldon --version`), Python version and OS. Use
  synthetic data. Never paste API keys, session tokens or real prompts.
- **Improve the docs.** If the README or `docs/` confused you, a pull request that
  fixes it is welcome.
- **Improve `seldon scan`.** Examples of real call-site shapes that the scanner misses
  or misreads are especially useful. Send a minimal synthetic snippet.

Questions about accounts, billing or the hosted service go to
[seldon-ai.com/contact](https://seldon-ai.com/contact). Report security issues
privately, following [SECURITY.md](SECURITY.md).

## Development setup

You need Python 3.10 or later.

```sh
git clone https://github.com/Deep-Insight-Labs/seldon-python
cd seldon-python
python -m venv .venv && . .venv/bin/activate
python -m pip install -e '.[dev]'
python -m ruff check . && python -m ruff format --check .
python -m mypy --strict src/seldon_sdk scripts/typecheck_example.py
python -m pytest -q
```

Tests replace HTTP with `httpx.MockTransport`, the keychain with the `Login` store
seam, and local execution with `Runner.load`. They make no network calls, and new
tests must not either. `python -m build` followed by
`python scripts/verify_wheel.py dist/*.whl` checks the installed console script in a
fresh environment.

## Rules for changes

- **Contract digests stay stable.** The digest of a decorated function's contract is
  how Seldon and `seldon.lock.json` detect drift. A change that alters digests for
  unchanged declarations needs a stated migration.
- **Credentials never leave their place.** Tokens stay in the keychain or memory,
  never in files, logs, error messages or command-line arguments.
- **Confirmation stays human.** Publishing and activation require interactive
  confirmation of the exact revision. Spend authorization (`--yes` with a cap) is never
  inferred.
- **Retries stay idempotent.** Commands that create server state save a command ID
  first and reconcile through it.

## Pull requests

- Keep each pull request to one change, and explain why it is needed. For a bug fix,
  name the root cause.
- Add tests that fail without your change.
- Update the README or `docs/` for user-visible changes, and add an entry under
  `## Unreleased` in [CHANGELOG.md](CHANGELOG.md).
- CI must pass on every supported Python and Pydantic version in the matrix.
- Sign off each commit (`git commit -s`) to certify the
  [Developer Certificate of Origin](https://developercertificate.org/).

## License

By contributing, you agree that your contributions are licensed under the
[Apache License 2.0](LICENSE).

Everyone taking part is expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
