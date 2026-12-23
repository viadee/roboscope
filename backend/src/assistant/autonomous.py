"""Autonomous building (GLOSSARY; ADR-0010): in a conversation whose user switched
it on, building a test in the conversation's own workspace and session runs
without the user's click.

What changes is one decision in `approval`: an action of `ALLOWED`, for this
conversation, runs at once as the conversation's owner instead of waiting as a
pending action. It is stored and audited like an approved one, marked
`automatic`. Every check the action has runs unchanged: the endpoint's flags and
roles, the target map, the session limit, the diff digest, masking. Everything
else (a publish, anything irreversible, any other action) still waits for the
user; so does the accept, unless the user also switched on that a proven change
goes into the project at once (`accepts`, ADR-0011), and the start of a session on
the desktop, which takes the user's own mouse. Writing workspace files, dry runs, the diff, steps and
observations in the session and stopping it need no approval in any
conversation; here a session step is held to the change check's keyword rules
(`step_refusal`).

The accept itself is only proposed once the change has passed (`hold`): the server
reads that from the last run, and the card says when the tests check less than
before (`note`).

The model has no way to the switch: its endpoint lies below `/assistant`, outside
the action catalog, and no tool sets it. It is read fresh at every decision,
with the flags and the role floor, so switching it off, or an administrator
switching the flag off, holds from the next action on.
"""

from pathlib import PurePosixPath

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.assistant import actions, operations, publish, repair, sessions, workspace, workspace_runs
from src.assistant.models import Conversation, PendingAction
from src.assistant.tools import ToolContext
from src.auth.constants import Role
from src.auth.models import User
from src.execution.models import ExecutionRun, RunStatus
from src.governance.dependencies import _role_at_least
from src.governance.flags import resolve_flag
from src.repos.models import Repository
from src.settings.service import get_setting_value

FLAG = "assistantAutonomousBuilding"
ROLE_KEY = "features.assistantAutonomousBuilding.role"

# The allow-list, fixed in code and never configuration: the only actions that
# run without the user's click, and only for the conversation they are part of.
# An action added later asks until someone adds it here (`test_autonomous.py`).
ALLOWED = frozenset({sessions.START, workspace_runs.RUN})

MANUAL = (
    "Not run automatically: the change check refused it ({why}). Read the change and "
    "approve it yourself if it is right."
)
UNPROVEN = (
    "In autonomous building only a change whose last run passed is proposed: run it "
    "(propose_workspace_run) and correct it until it passes. If that is not possible, tell the "
    "user what is wrong and propose nothing."
)
WEAKER = "Look closely: {why}. A pass says less then."
DESKTOP_ASKS = "It takes over the mouse and the keyboard of this computer, so it always asks."
STEP = (
    "Error: not run: autonomous building runs no step with {risk} in a session. Build without it."
)


def refusal(db: Session, user: User) -> str | None:
    """Why `user` may not have autonomous building now, or None."""
    if not resolve_flag(db, FLAG).value:
        return "Autonomous building is switched off on this instance."
    if why := sessions.refusal(db, user):  # it builds with test building's tools
        return why
    try:
        floor = Role(get_setting_value(db, ROLE_KEY) or Role.EDITOR)
    except ValueError:
        floor = Role.ADMIN  # a mistyped floor closes, never opens
    if not _role_at_least(user, floor):
        return f"Autonomous building needs the role {floor.value} or higher."
    return None


def on(ctx: ToolContext) -> bool:
    """Switched on for this conversation now and allowed for its user; never in a
    repair (its envelope has its own rules). Read from the database, not the
    turn's copy: the user may switch it off while the turn runs."""
    if ctx.envelope is not None:
        return False
    stored = ctx.db.scalar(
        select(Conversation.autonomous).where(Conversation.id == ctx.conversation.id)
    )
    return bool(stored) and refusal(ctx.db, ctx.user) is None


def accepts(ctx: ToolContext) -> bool:
    """Whether a proven change goes into the project without the click (ADR-0011)."""
    stored = ctx.db.scalar(
        select(Conversation.auto_accept).where(Conversation.id == ctx.conversation.id)
    )
    return bool(stored) and on(ctx)


def decide(ctx: ToolContext, name: str, values: dict) -> tuple[bool, str | None]:
    """Whether the checked action runs without the click, and, for a listed one
    that asks after all, why (shown on its card)."""
    cid = values.get("conversation_id")
    if name == workspace.ACCEPT and type(cid) is int and cid == ctx.conversation.id:
        why = note(ctx, name, values)  # its tests check less: the user looks at it
        if why or not accepts(ctx):
            return False, why
        try:
            hold(ctx, name, values)  # again: a plan's step may come later
        except ValueError as e:
            return False, str(e)
        return True, None
    if name not in ALLOWED or type(cid) is not int or cid != ctx.conversation.id:
        return False, None
    if actions.classify(name, values) != actions.CHANGE or not on(ctx):
        return False, None
    if name == sessions.START and values.get("runs_in") == "desktop":
        return False, DESKTOP_ASKS
    if name == workspace_runs.RUN and (why := run_refusal(ctx, values)):
        return False, MANUAL.format(why=why)
    return True, None


def hold(ctx: ToolContext, name: str, values: dict) -> None:
    """ValueError unless the change to accept or publish has passed: here nobody
    watched the runs, so "it passes" is read from them, never taken from the model.
    The last run of the workspace must have run exactly this change, cover every
    test file it touches, and have passed."""
    if name not in (workspace.ACCEPT, publish.PUBLISH) or not on(ctx):
        return
    if values.get("conversation_id") != ctx.conversation.id:
        return
    last = ctx.db.scalars(
        select(PendingAction)
        .where(
            PendingAction.conversation_id == ctx.conversation.id,
            PendingAction.action == workspace_runs.RUN,
            PendingAction.operation.is_not(None),
        )
        .order_by(PendingAction.id.desc())
    )
    last = next((a for a in last if a.values.get("repo_id") == values["repo_id"]), None)
    if last is None:
        raise ValueError(f"Not proposed: the change was never run. {UNPROVEN}")
    if last.values.get("diff_sha256") != values.get("diff_sha256"):
        raise ValueError(f"Not proposed: the change is not the one the last run ran. {UNPROVEN}")
    run = ctx.db.get(ExecutionRun, int(operations.parse(last.operation)[1]))
    if run is not None:
        ctx.db.refresh(run)
    if run is None or run.status != RunStatus.PASSED:
        state = run.status if run else "gone"
        raise ValueError(f"Not proposed: the last run of the change is {state}. {UNPROVEN}")
    ran = PurePosixPath(run.target_path)
    for rel in workspace.changed(workspace._home(ctx.conversation.id, values["repo_id"])):
        if rel.endswith(".robot") and not PurePosixPath(rel).is_relative_to(ran):
            raise ValueError(f"Not proposed: the last run did not run {rel}. {UNPROVEN}")


def note(ctx: ToolContext, name: str, values: dict) -> str | None:
    """What the user should know before accepting: the tests check less than before.
    A note, no refusal: the user may have asked for it."""
    if name != workspace.ACCEPT or values.get("conversation_id") != ctx.conversation.id:
        return None
    if not on(ctx):
        return None
    why = repair.weakening(workspace._home(ctx.conversation.id, values["repo_id"]))
    return WEAKER.format(why=why) if why else None


def run_refusal(ctx: ToolContext, values: dict) -> str | None:
    """The unattended repair's change check (`repair.change_refusal`, its path
    rule too), for code the model wrote and nobody read: why it may not run
    without the click."""
    repo = ctx.db.get(Repository, values["repo_id"])
    if repo is None:
        return "there is no such repository"
    home = workspace._home(ctx.conversation.id, repo.id)
    try:
        return repair.change_refusal(home) or repair.path_refusal(home, values.get("path"))
    except workspace.NoWorkspaceError:
        return "there is no workspace"


def step_refusal(ctx: ToolContext, keyword: str, args: list[str]) -> str | None:
    """Why a session step does not run in autonomous building: the change check's
    keyword rules (`repair.step_refusal`), with one exception, importing the
    Browser library bare, which a web session needs first."""
    if not on(ctx):
        return None
    if repair._norm(keyword) == "importlibrary" and args == ["Browser"]:
        return None
    if repair._norm(keyword) == "startprocess" and sessions.on_desktop(ctx):
        return None  # the server starts the target's own program, nothing else
    risk = repair.step_refusal(keyword, args)
    return STEP.format(risk=risk) if risk else None
