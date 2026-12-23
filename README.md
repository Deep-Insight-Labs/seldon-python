# Seldon Python SDK

`seldon-sdk` is the Python client and `seldon` command-line tool for
[Seldon](https://seldon-ai.com) Functions. A Function is an LLM call your application
makes. Seldon optimizes it into a cheaper or faster revision and serves it behind a
stable name. With this package you can:

- **call Functions from Python** as typed, validated functions;
- **manage Functions from scripts and CI**: import a call, add examples, run a
  bounded optimization, read the comparison and activate a revision;
- **keep code and Seldon in step** with a lockfile that detects prompt or schema drift;
- **run eligible Functions locally** with [`seldon-runtime`](https://github.com/Deep-Insight-Labs/seldon-runtime).

The SDK is a client for the hosted service. To optimize a call on your own machine
without an account, use the open-source
[Seldon Compiler](https://github.com/Deep-Insight-Labs/seldon-compiler) instead. The
project is unrelated to SeldonIO.

This is a development preview. Commands and APIs may still change between releases.

## Before you start

1. [Sign up](https://seldon-ai.com/sign-up) for a workspace.
2. Copy the API key from your first dashboard visit, or create one under **API keys**.
3. Install the SDK. It needs Python 3.10 or later:

   ```sh
   python -m pip install 'seldon-sdk[login]'
   export SELDON_API_KEY=sk-seldon-...
   ```

The `login` extra adds secure keychain storage for CLI sessions. Core dependencies are
httpx and Pydantic 2.11 or later.

You can also create, compare and activate Functions in the dashboard, and call them
with any OpenAI-compatible client; see the [Functions quickstart](https://seldon-ai.com/docs/functions/quickstart).

## Call a Function from Python

Declare the Function's contract with type annotations. The function body never runs;
calls go to Seldon.

```python
from pydantic import BaseModel
import seldon_sdk as seldon


class Classification(BaseModel):
    label: str


@seldon.function(
    model="your/reference-model",
    prompt="Classify {text}",
    example={"text": "A synthetic sample"},
)
def classify(text: str) -> Classification: ...


result = classify("My invoice is wrong")  # a validated Classification
```

- **Inputs are validated before any request.** The annotations become a frozen
  contract with a digest, so changing a prompt or type is detectable (see
  [Keep code and Seldon in step](#keep-code-and-seldon-in-step)).
- **Prompts use `{name}` placeholders only.** Format specifiers, attribute access and
  repeated names are rejected. Strings are inserted as-is; other values as compact
  JSON (`true`, `null`), which can differ from Python's `str.format`. The output must be
  an object or array.
- **Failures are explicit.** Each call uses one idempotency key for up to three
  attempts on transport or capacity errors. If the Function path is unavailable, the
  SDK falls back to the original reference request by default; `fallback="never"`
  raises instead. Authentication, funding and input errors never fall back.
- **Drift and invalid output.** If your local contract no longer matches Seldon's, the
  call uses your current local reference request by default; `on_drift="raise"`
  rejects it. Invalid Function output raises by default.
- **Metadata.** `classify.call_with_info(...)` returns `(result, metadata)`, and
  `on_call=` receives the same metadata once per call. Errors expose `param`,
  `execution_id` or `correlation_id` where they apply.
- **Lifecycle.** Sync declarations reuse one HTTP client per thread, and async ones
  one per event loop. Call `seldon.close()` or `await seldon.aclose()` at shutdown. A
  sync Function can't be called from inside a running event loop; declare it
  `async def` there.
- **Reference mode.** `SELDON_MODE=reference` sends every call to the original
  request.

Testing without a network:

```python
from seldon_sdk.testing import stub

with stub(classify, returns={"label": "sample"}) as calls:
    assert classify("input").label == "sample"
assert calls == [{"text": "input"}]
```

## Manage Functions from the command line

The management commands act on your workspace as you, through a browser login. An API
key is never enough for management.

```sh
seldon login
seldon import --source operation.json
seldon examples import FUNCTION_UUID --file examples.jsonl --replace
seldon optimize FUNCTION_UUID --cap 2.00 --yes --wait
seldon report FUNCTION_UUID --run RUN_UUID
seldon publish FUNCTION_UUID --revision REVISION_UUID
seldon activate FUNCTION_UUID --revision REVISION_UUID
```

| Step | What it does |
| --- | --- |
| `import` | Uploads one captured request, or a `kind: template` source, as a new Function. `--offline` validates the file without contacting Seldon or reading credentials. |
| `examples import` | Replaces the Function's evaluation examples after validating every row. |
| `optimize` | Starts a comparison run. `--cap` sets the maximum USD the run may spend, and `--yes` authorizes that cap. `--wait` follows progress; interrupting the wait doesn't cancel the run. |
| `report` | Shows the comparison for a run: quality, cost and latency of each alternative against the original. |
| `publish`, `activate` | Make a chosen revision available, then route the Function's stable name to it. Both ask for interactive confirmation of the exact revision. |
| `status` | Shows the Functions in your lockfile, or in your workspace, with seven-day usage. |
| `cancel` | Cancels a run explicitly. |

No command deploys code. Optimization never publishes or activates anything by
itself, and authorization is never inferred from an earlier success. Test your
application against a published revision before activating it.

`seldon login` needs no configuration for the hosted service. It uses the device flow:
the terminal shows a code, and you confirm the same code on a "Seldon CLI" page in your
browser. Approve only a code you requested yourself. To use a different identity
provider client, set `SELDON_WORKOS_CLIENT_ID`; other origins always need their own
client.

[Managing Functions](docs/management.md) covers sessions, the local association file,
retries, evaluation evidence and serving the original request before optimizing.

## Keep code and Seldon in step

```sh
seldon export your_package.operations --out sources.json
seldon lock set your_package.operations:classify FUNCTION_UUID --module your_package.operations
seldon check your_package.operations
seldon sync your_package.operations --json
```

- `export` writes one importable source object per decorated function. It imports only
  the modules you name, with network connections blocked. Python imports can still
  have filesystem side effects.
- `lock` records which Function each declaration belongs to in `seldon.lock.json`.
  Commit that file. It holds IDs and digests, never prompt text.
- `check` reports which fields changed since the lockfile was written. When you are
  logged in it also compares with the server; `--offline` skips that. For template sources,
  `check --function FUNCTION_UUID --template-file prompt.txt --syntax python_format`
  compares segment digests without uploading text.
- `sync` uploads changed declarations, where your workspace enables it.

`SELDON_LOCKFILE` overrides the usual search upward from the declaring module.

## Find call sites

`seldon scan PATH --json` lists Python call sites that look like LLM requests. It parses
the code without importing or uploading it, and makes no claim about call volume.
`--suggest` ranks candidates for import. `--format sdk` proposes a typed declaration
when it finds a fixed template. Review results at the real call site.
`seldon skill print` prints a packaged instruction file that coding agents can follow
for this workflow.

## Run Functions locally

Some Function revisions can run on your own hardware. This needs the separately
installed runtime:

```sh
python -m pip install 'seldon-sdk[local]'
seldon function pull FUNCTION_UUID --out bundle.json
seldon function verify FUNCTION_UUID
seldon function run FUNCTION_UUID --input inputs.json --fallback raise --no-telemetry
```

- `pull` validates and saves the bundle without loading model weights.
- `verify` replays the revision's conformance set and reports agreement and latency.
  This is not an evaluation of your whole workload.
- `run` verifies automatically.
- `--fallback seldon` lets failed steps call the hosted service and is billed;
  `--fallback raise` keeps failures local.

In Python, declare `local=True`, with `local_fallback="seldon"` or `"raise"`, and
optionally `telemetry=False`. The [runtime README](https://github.com/Deep-Insight-Labs/seldon-runtime#run-a-hosted-function-locally)
explains eligibility, verification, refresh and what runs where. For GLiNER2 models,
install CPU PyTorch as described there.

## Private installations

Organizations running their own Seldon installation use operator-issued installation
tokens instead of the hosted browser login. They can register their own model
endpoints. See [Private installations](docs/private-installations.md).

## Development

```sh
python -m pip install -e '.[dev]'
python -m ruff check . && python -m ruff format --check .
python -m mypy --strict src/seldon_sdk scripts/typecheck_example.py
python -m pytest -q
```

Tests replace HTTP through `httpx.MockTransport`, the keychain through the `Login`
store seam, and local execution through `Runner.load`. They make no network calls.
Tests that exercise the real management API and persistence live with the server.
See [CONTRIBUTING.md](CONTRIBUTING.md), and [docs/releasing.md](docs/releasing.md) for
releases.

Report security issues privately as described in [SECURITY.md](SECURITY.md).

## License

Apache License 2.0; see [LICENSE](LICENSE). The license covers this client, not the
hosted Seldon service.
