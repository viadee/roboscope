# RoboScope

Robot Framework test management, extended into a harness that lets a coding agent build and maintain tests for applications it can only see from the outside.

## Language

### Harness

**Harness**:
The tools, guard rails and feedback that an external agent uses to explore applications and to write, run and repair Robot Framework tests. It contains no model and no agent loop of its own.
_Avoid_: Agent, bot, AI assistant

**Target**:
One application or system that takes part in a tested process and that the agent can reach only from the outside.
_Avoid_: App, SUT, system

**Target map**:
The file in a test project that records, per target, its technology, the agreed access approach, the library used and the addresses the agent may touch.
_Avoid_: Evaluation file, config, inventory

**Session**:
A live context that holds open connections to one or more targets and executes single keywords against them between agent calls.
_Avoid_: Run, REPL, connection

**Observer**:
The part of the harness that reads the current state of one target technology and returns it as a digest.
_Avoid_: Inspector, scraper, adapter

**Digest**:
A size-bounded summary of a state or a failure that carries what the agent needs to decide its next step and points to the full artifact instead of including it.
_Avoid_: Report, log, summary, snapshot

**Server mode**:
Use of the harness against a RoboScope server, so that team environments, team runs and the audit log apply.
_Avoid_: Remote mode, online mode

**Local mode**:
Use of the harness on the agent's own machine without a RoboScope server.
_Avoid_: Offline mode, standalone mode

**Assistant**:
The part of RoboScope that takes a user's wish in the chat, proposes a plan and carries it out with the user's rights.
_Avoid_: Bot, copilot, agent (the agent is the user's own coding agent outside RoboScope)

**Conversation**:
One stored exchange between a user and the assistant, including its plan, its actions and their outcomes.
_Avoid_: Chat session (a session holds connections to targets), thread

**Action**:
One function of the application the assistant can perform, classified as reading, changing or irreversible.
_Avoid_: Tool, command, endpoint

**Plan**:
The ordered list of actions the assistant proposes for a wish, shown to the user before anything changes.
_Avoid_: Workflow, script, proposal

**Approval**:
The user's recorded consent to a changing action or to a whole plan, without which the server does not execute it.
_Avoid_: Confirmation dialog, permission

**Workspace**:
The assistant's own copy of a repository for one conversation, apart from the shared working copy, whose changes reach the project only as an accepted diff.
_Avoid_: Sandbox, draft branch, scratch

**Repair**:
The assistant's proposal to change a failing test so that it passes again, always a diff a person accepts or merges.
_Avoid_: Auto-fix, heal (the runtime self-healing is a different thing)

**Envelope**:
The fixed set of things an unattended repair, or autonomous building, may do without a person.
_Avoid_: Permissions, policy, allow list

**Autonomous building**:
A mode of one conversation, switched on by its user, in which the assistant builds and runs a test in its workspace without asking for each step, and asks only for the accept of the diff and anything outside its envelope.
_Avoid_: auto-approve, autopilot (the switch in the interface is labelled "Auto mode")

**Auto-accept**:
The user's choice, within autonomous building, that a change goes into the project without a click once its last run passed and its tests check no less than before.

**Desktop session**:
A session in which the assistant drives a Windows program of the target map on the desktop of the computer RoboScope runs on.
