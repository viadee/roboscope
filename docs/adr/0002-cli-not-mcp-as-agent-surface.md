# The agent talks to a CLI, not to an MCP server

The agent-facing surface of the harness is a standalone command line tool (`roboscope`, package `robotframework-roboscope`) plus a short skill text, not an MCP server. MCP loads every tool schema into every agent session; a CLI costs a few lines of skill description and reveals detail on demand through `--help`. It also works in CI and for humans, and its output can be filtered by the agent.

## Consequences

An MCP wrapper may be added for clients without a shell. It must stay a thin shell around the same commands, with no logic of its own and no more tools than there are commands.
