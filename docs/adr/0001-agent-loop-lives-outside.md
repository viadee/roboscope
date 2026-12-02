# The agent loop lives outside RoboScope

The harness ships tools, guard rails and digests; the reasoning loop belongs to the user's own coding agent (Claude Code, Copilot, Cursor, Codex). The harness itself never calls a model and holds no provider keys. We chose this because vendor loops improve faster than one we could maintain, and because it keeps the harness deterministic, testable and usable in closed networks.

## Considered Options

- **Loop inside RoboScope** (the original idea): needs model operations, keys and cost control in the product, and ages with every vendor release.
- **Loop outside** (chosen).

## Consequences

Testers without a coding agent are not served by the harness alone. A loop in the web UI is planned for them; it must sit on top of the same sessions, observers and digests and must not add a second tool layer. The existing single-prompt AI generation is frozen until that loop replaces it.
