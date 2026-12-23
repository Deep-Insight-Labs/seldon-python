# Private installations

Organizations that run their own Seldon installation authenticate with an
operator-issued installation token instead of the hosted browser login. The token is
separate from the API keys applications use to call Functions. It is also separate
from the open-source compiler's model credentials.

## Logging in

```sh
export SELDON_BASE_URL=https://seldon-api.customer.example
export SELDON_AUTH_MODE=installation
# Supply SELDON_INSTALLATION_TOKEN through your secret mechanism.
seldon login
seldon whoami
seldon import --source operation.json
seldon logout
```

**Supplying the token.**
- **Environment variable.** `SELDON_INSTALLATION_TOKEN` is the default.
  `--installation-token-env NAME` reads a different variable, so the secret never
  appears in command-line arguments.
- **File.** `--installation-token-file /protected/installation.key` reads it from a
  file. On POSIX systems the file must be a regular file owned by you, with no group or
  other permissions (`chmod 600`), and symlinks are refused. Where these checks aren't
  available, use the environment or the keychain.
- **Only one source.** Don't supply both a token file and an environment token.

**How the token is checked.**
- A successful login can store the token in the secure keychain, scoped by
  authentication mode, origin and profile.
- The hosted default origin is refused in installation mode.
- Every management call validates the token against the installation. There is no
  WorkOS request, JWT inference, plaintext credential file or automatic hosted
  fallback.
- Serving API keys can't log in.

**Logging out.** `logout` deletes the selected keychain entry, and
`logout --all-profiles` deletes all recorded installation entries. Neither revokes the
token on the server or removes an environment variable or file you supplied; remove
those separately. Revocation belongs to the installation administrator.

## Registering models

An installation can use your own model endpoints:

```sh
seldon models list
seldon models register --config model.json
seldon models test REVISION --wait
seldon models enable REVISION
seldon models disable REVISION
seldon models revoke REVISION --yes
```

- **The config file** gives the endpoint, upstream model, capabilities and limits.
- **Keys.** Supply the key through `SELDON_MODEL_API_KEY`, or choose a variable with
  `--api-key-env NAME`. Keys inline in JSON or as command-line values are rejected.
- **Mounted secrets.** To use a credential the operator has mounted, add
  `"mounted_secret": {"name": "model_key", "version": "v1"}` to the config. The CLI
  then forwards only that reference and reads no environment key. `secret_ref` is not
  a supported field.
- **Disabled until enabled.** Registration and testing leave the revision disabled.
- **Timeouts.** After a timed-out registration or test, check the model's status
  before starting another operation.

## Optimizing with your own models

For an optimization funded by your own models, `--customer-config customer-run.json`
supplies:

- the model bindings;
- the compiler roles;
- compile resource limits;
- separate serving limits.

It contains revision identifiers and limits, **not keys or endpoint URLs**. Register
and test the endpoints first, then bind each model label your Function uses to its
enabled revision:

```json
{
  "bindings": {"original": "11111111-1111-4111-8111-111111111111"},
  "roles": {
    "candidates": ["original"],
    "generation": "original",
    "construction": "original",
    "judge": "original",
    "evaluator": "original"
  },
  "limits": {"max_calls": 1000, "max_output_tokens": 1000000, "max_seconds": 600, "max_concurrency": 4},
  "serving_limits": {"max_calls": 10, "max_output_tokens": 10000, "max_seconds": 30, "max_concurrency": 1}
}
```

```sh
seldon optimize FUNCTION_UUID --customer-config customer-run.json --objective quality --yes --wait
```

- **Replace the example UUID** with your real offering revision, and choose limits
  that suit the workload. Admission can refuse an insufficient budget before anything
  is sent.
- **`max_cost_usd`** inside the limits works only when every model has known prices.
  Missing prices stay unknown, never zero.
- **Retries.** `--yes` authorizes this resource contract. The SDK keeps the run
  identity across retries, and refuses changed limits without `--new-run`.
- **Don't combine** `--customer-config` with the hosted `--cap` option.

## Invoking a specific revision

```sh
seldon invoke FUNCTION --revision REVISION --input inputs.json
```

This invokes an immutable revision through installation management authorization.
`--original` runs the original workflow instead.

- **Safe retries.** The command prints its invocation ID to standard error before
  sending. After an unknown outcome, repeat the same inputs with `--command-id ID` to
  retrieve that invocation. A new command ID starts a new execution.
- **Applications are separate.** They keep calling the gateway with their own API
  keys.

From Python, use `Management.request` with `InstallationLogin` for the installation's
typed model API. The server owns model verification, enablement and revocation.
