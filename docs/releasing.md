# Releasing

This guide is for maintainers.

## Publishing a release

1. Update the version in `pyproject.toml` and add a `CHANGELOG.md` entry.
2. Merge to `main` through a pull request with passing CI.
3. Tag the merged commit as `v<version>` and push the tag.

The tag runs `.github/workflows/release.yml`, which reuses the Python and Pydantic CI
matrix. The workflow:

- refuses a tag that doesn't match `pyproject.toml` or whose commit isn't on `main`;
- publishes the distributions to TestPyPI;
- downloads that exact wheel and runs fresh-environment checks, with dependencies
  from PyPI;
- uploads the original checked distributions to PyPI.

A branch dispatch only builds and checks artifacts.

Registry versions are immutable. Don't replace an uploaded release or silently skip an
existing artifact.

## Publisher configuration

Publication uses GitHub OIDC trusted publishing; no registry token belongs in the
repository. Project `seldon-sdk` is registered on both registries:

| Registry | GitHub owner      | Repository    | Workflow    | Environment |
| -------- | ----------------- | ------------- | ----------- | ----------- |
| TestPyPI | Deep-Insight-Labs | seldon-python | release.yml | testpypi    |
| PyPI     | Deep-Insight-Labs | seldon-python | release.yml | pypi        |

Each registry also needs a matching GitHub environment and repository variable:

- `SELDON_SDK_TESTPYPI_PUBLISH_ENABLED=true` enables the TestPyPI upload.
- `SELDON_SDK_PUBLISH_ENABLED=true` enables the PyPI upload. It also needs a
  successful TestPyPI install in the same workflow.

Before enabling production upload for a release that changes authentication, check
login, token rotation and remote logout against the live service. Local unit tests
don't establish them.
