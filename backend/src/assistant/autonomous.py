"""Autonomous building (GLOSSARY; ADR-0010): in a conversation whose user switched
it on, building a test in the conversation's own workspace and session runs
without the user's click.

What changes is one decision in `approval`: an action of `ALLOWED`, for this
conversation, runs at once as the conversation's owner instead of waiting as a
pending action. It is stored and audited like an approved one, marked
`automatic`. Every check the action has runs unchanged: the endpoint's flags and
roles, the target map, the session limit, the diff digest, masking. Everything
else (the accept, a publish, anything irreversible, any other action) still
waits for the user. Writing workspace files, dry runs, the diff, steps and
observations in the session and stopping it need no approval in any
conversation; here a session step is held to the change check's keyword rules
(`step_refusal`).

The model has no way to the switch: its endpoint lies below `/assistant`, outside
the action catalog, and no tool sets it. It is read fresh at every decision,
with the flags and the role floor, so switching it off, or an administrator
switching the flag off, holds from the next action on.
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.assistant import actions, repair, sessions, workspace, workspace_runs
from src.assistant.models import Conversation
from src.assistant.tools import ToolContext
from src.auth.constants import Role
from src.auth.models import User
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


def decide(ctx: ToolContext, name: str, values: dict) -> tuple[bool, str | None]:
    """Whether the checked action runs without the click, and, for a listed one
    that asks after all, why (shown on its card)."""
    cid = values.get("conversation_id")
    if name not in ALLOWED or type(cid) is not int or cid != ctx.conversation.id:
        return False, None
    if actions.classify(name, values) != actions.CHANGE or not on(ctx):
        return False, None
    if name == workspace_runs.RUN and (why := run_refusal(ctx, values)):
        return False, MANUAL.format(why=why)
    return True, None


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
    risk = repair.step_refusal(keyword, args)
    return STEP.format(risk=risk) if risk else None
