---
status: accepted
---

# rf-mcp is the session engine behind the CLI

Sessions that execute single keywords across Browser, database, REST and desktop libraries already exist in rf-mcp. The CLI drives a local rf-mcp server instead of implementing its own session core, and the agent never sees rf-mcp's tool schemas. All communication with rf-mcp lives in one module, so the engine can be replaced without touching digests, observers, guard rails or server mode.

A prototype against rf-mcp 0.36.0 (2026-11-30) confirmed the three preconditions: one session held a Browser page and a SQLite connection at the same time; the page state shrank from about 20,500 tokens (rf-mcp `application_state`) to about 100 tokens as a digest of the same page; and the recorder's selector synthesis ran unchanged on element snapshots collected through the session.

## Considered Options

- **Own session core on the Robot Framework API**: rebuilds what exists.
- **RobotCode REPL**: technology-neutral and maintained; the fallback if the prototype fails. rf-mcp 2.0 is itself being rebuilt on it.
- **rf-mcp** (chosen, pending prototype).

## Consequences

- rf-mcp 0.36 exposes 19 tools whose schemas cost about 11,300 tokens per agent session; an unreleased 2.0 replaces them with eight on top of RobotCode. The single-module rule exists so that this switch costs one file.
- rf-mcp caps the length of returned strings. Observers must reduce data inside the target and transfer it in small pieces, or the cap must become configurable upstream.
- Selector synthesis ranks candidates but does not check them against the live page. In the prototype the top candidate was ambiguous for two of nine distinct elements. The web observer must run the existing uniqueness verification against the session before it prints a locator.
