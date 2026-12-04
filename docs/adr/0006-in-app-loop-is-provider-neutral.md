# The in-app loop is our own, small and provider-neutral

ADR-0001 keeps the loop outside for users who bring a coding agent and announces a loop in the web UI for those who do not. That in-app loop is a small tool-calling loop in the backend that speaks the two wire formats the provider management already supports (Anthropic and OpenAI-compatible, which covers OpenAI, OpenRouter and Ollama). It is not built on a vendor agent SDK.

We chose this because a vendor SDK binds the feature to one provider, while customers in closed networks run a local model behind an OpenAI-compatible endpoint. A vendor SDK would also add a second runtime to the offline distribution. The earlier lean towards an existing vendor loop is withdrawn for the in-app case; it still holds for the loop outside.

## Considered Options

- **Vendor agent SDK**: best loop quality for one provider, unusable for the others, heavier to ship offline.
- **Own provider-neutral loop** (chosen): fewer features, but one code path for every configured provider.

## Consequences

We own turn handling, tool-call parsing for two formats, context trimming and budgets. The loop stays deliberately plain: no sub-agents, no memory beyond the stored conversation. Models without tool calling cannot drive the assistant, and the provider settings must say so. Long operations (runs, environment builds) are dispatched as the existing background tasks; a turn ends when one starts and resumes on its completion event, so the single background worker is never held by a conversation.
