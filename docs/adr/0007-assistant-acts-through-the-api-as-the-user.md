# The assistant acts through the API as the user, and the server enforces approval

The assistant does not click through the interface and has no rights of its own. It calls the application's HTTP API in-process with the identity of the logged-in user, so role floors, feature flags and the audit log apply unchanged; audit entries carry the conversation they came from. It sees the API through three tools (find, describe and call an action) over a curated catalog generated from the API schema, instead of one tool per endpoint, and uses the harness core as a library for sessions, observers and digests.

Approval is enforced by the server, not left to the model. Reading runs without asking. A changing action is stored as pending and executes only after the user approves it, singly or as a whole plan. Deleting and anything irreversible always asks singly. Secret values, roles, identity providers, API tokens and the emergency bypass are outside the catalog; the assistant links to their views instead.

We chose this because content the assistant reads (pages of a target, test output, repository files) can contain instructions. If approval lived in the prompt, such content could talk the model into a change. With approval in the server, the worst a hostile page achieves is a pending action the user declines.

## Considered Options

- **Drive the UI** like a user: slow, brittle, and bypasses nothing useful.
- **One tool per endpoint**: about two hundred tool schemas in every turn, the token cost that made us choose a CLI over MCP in ADR-0002.
- **Service account with its own rights**: a second permission model to keep in step with the first.
- **API as the user with a small catalog interface** (chosen).

## Consequences

Every endpoint needs a classification (read, change, irreversible, excluded); an unclassified endpoint is not in the catalog, so a new endpoint is invisible to the assistant until someone decides. Content goes to the model only after the run environment's secret values are masked. The model provider is an outbound destination the administrator opts into per provider, and the chat names the provider in use.
