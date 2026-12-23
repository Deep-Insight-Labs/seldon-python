# Security policy

Report suspected vulnerabilities privately to **security@seldon-ai.com**. Include the
SDK version, the affected boundary (login and credential storage, management
commands, Function calls or local execution), and a minimal reproduction using
synthetic data. Do not open a public issue containing credentials, customer data or
an unpatched exploit. Never include live API keys, session tokens or keychain
contents.

This project is a preview. Security fixes target the latest release; there is no
support window for older previews.

The SDK stores refresh tokens only in the operating system keychain and keeps access
tokens in memory. Credentials and saved associations are bound to one origin, and no
credentials are forwarded on redirects. Management requires a user session or an
installation token; serving API keys never grant management access.
