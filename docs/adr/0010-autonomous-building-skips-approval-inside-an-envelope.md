# Autonomous building skips the approval click inside an envelope; the diff is the approval

> Amended by ADR-0011: the user can also let a change whose run passed go into the project without the click.

Building one test in the chat takes many approvals: the session start, then every run of the changed test, each a card to read and click. ADR-0007 puts approval in the server so that content the assistant reads cannot talk it into a change. Autonomous building keeps that, for one conversation whose user switched it on: a fixed allow-list of actions, the start of a session on a target of the map and a run of the conversation's own workspace, runs at once as that user, stored and audited like an approved action and marked as approved automatically. Everything that already ran without approval (workspace files, dry runs, the diff, session steps and observations, stopping the session) stays as it is. Every check of each action still runs; only the click is replaced.

A run executes code the model wrote and nobody read, so before an automatic run the change check of the unattended repair (ADR-0008) is applied, the same code and the same denied keywords: a change that fails it is not run but goes back to the approval card, with the reason. A session step is held to the same keyword rules, with one exception, importing the Browser library bare, which a web session needs; a refused step is an error the model reads, since a step has no card.

Accepting the workspace, publishing it, everything irreversible and every other action still ask. In this mode the server refuses to propose the accept or the publish until the workspace's last run ran exactly this diff, covered every changed test file and passed (`autonomous.hold`), so "it passes" is the server's finding and not the model's claim; the card warns when the changed tests check less than before. The result of autonomous building is a finished test whose last run passed, in the workspace, and the user approves once, on the diff.

The switch is the user's alone: its endpoint is outside the action catalog, no tool sets it, it is off for every new conversation, and it needs the flag `assistantAutonomousBuilding` (registered off), test building, and a role floor (editor). It is read fresh at every decision, so switching it off holds from the next action.

## Considered Options

- **Keep every approval**: safe, but building a test is a click per step, and people approve by habit, which is worse than an envelope.
- **Approvals given in advance per action type, configurable**: rejected in ADR-0008; one wrong setting makes a page under test an operator.
- **Auto-approve everything changing in the conversation**: a hostile page could reach installs, settings, repositories and pushes.
- **A fixed envelope of building actions, the diff approved once** (chosen).

## Consequences

The trade-off is speed against a person reading each step: in this mode nobody reads a run's code before it runs. What bounds that is the envelope (only the conversation's own workspace and session, only targets of the map), the static change check, the whole-run guard, masking, and the user reading the diff before it reaches the project. The change check cannot see a keyword name assembled at run time and handed to a user keyword that already existed (ADR-0008). An action added later asks until someone adds it to the allow-list in code. Unattended repair is unchanged and keeps its own flag.
