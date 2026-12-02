---
status: accepted
---

# The CLI package holds the logic it shares with the server

The CLI is a separate distribution in this repository: package `robotframework-roboscope`, command `roboscope`, in the top-level directory `cli/`. Logic that both the server and the CLI need (selector synthesis and verification, report parsing, run resolution, failure digest) moves into that distribution as pure modules with no web-server, database or model imports. The backend consumes the distribution as a path dependency, exactly as it already consumes the vendored `robotframework-roboscopeheal` through `[tool.uv.sources]`. So the CLI installs into a test project without the server, and the server keeps one copy of the logic. A module moves only when a ticket first needs it in the CLI; until then it stays in `backend/src/`.

## Considered Options

- **CLI imports from `backend/src`**: drags FastAPI, SQLAlchemy and the rest of the server into the test project's environment.
- **A third, core-only distribution**: one more package to build and version with no consumer the CLI distribution does not already serve.
- **Shared core inside the CLI distribution** (chosen).

## Consequences

Moved modules keep their existing tests. Anything that moves must stay free of server imports, and the release and offline-bundle scripts must ship the CLI wheel next to the heal wheel once the backend depends on it.
