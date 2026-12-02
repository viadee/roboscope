# Unattended repair acts in a fixed envelope as the enabling user; the pull request is the approval

A failing scheduled run can start a repair with no person present. ADR-0007 puts approval in the server and gives the assistant no rights of its own, and unattended repair keeps both: it runs with the identity of the user who switched repair on for the repository, and is refused when that user is inactive or no longer editor. What replaces the per-action approval is an envelope fixed in code: reading actions, a headless server session on a mapped target, the file tools of the workspace, dry run, and runs of the workspace. No other action is callable, whatever the model asks. Before anything runs, the change is checked: no added or changed imports, no code-evaluating keywords, no inline code, only test, resource and data files.

A repair never merges. It ends in a pull request, or a pushed branch with a link, or a proposal waiting in a conversation, and it proposes only when the changed test passes. The person who merges gives the approval.

We chose this because the alternative ways to act without a person each open a hole: a model that can call changing actions unattended can be talked into them by a page or a log, and a model that can run code it wrote owns the server.

## Considered Options

- **A service account with its own rights**: rejected in ADR-0007; a second permission model.
- **Approvals given in advance per action type**: the envelope would be configuration, and one wrong setting makes a hostile page an operator.
- **Repair proposals only as waiting conversations**: safe, but a team that works by review gets nothing in its review queue.
- **Fixed envelope as the enabling user, ending in a pull request** (chosen).

## Consequences

A repair cannot install a package, change an environment or touch another repository, even when that would fix the test; it reports instead. Repair needs a target map. When the enabling user loses the editor role or is deactivated, repairs for that repository are refused at the trigger and the refusal is audited, while the switch stays on, so the switch shows who it acts as. The envelope, the change check, and the rule that a repair's own run never starts another repair are fixed in code. Only the limits are settings: tokens per repair, minutes per repair, repairs per repository and day.

The change check is static. It cannot see a keyword name that is assembled at run time and handed to a user keyword that already existed, so the envelope leans on the whole-run guard and on the pull request being read by a person.
