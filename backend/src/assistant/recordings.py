"""Recording a test in the chat (ADR-0011): the assistant offers a recording, the user
starts, does and saves it in the conversation, and the assistant goes on with the file.

The tool (`offer_recording`) starts nothing: it only shows a card with a Start button. The
card uses the recorder's own endpoints as the user, from the user's browser, so what the
recorder checks (who sits at the computer, the role) holds; they stay out of the action
catalog. What was recorded is saved into the conversation's workspace, not the project
(`save`): it reaches the project like every change, as an accepted diff.

The change check of autonomous building compares a changed test with its base. For a
recorded file that base is the recording as RoboScope wrote it (`workspace.recorded`), so
its imports and its program start, which the user made, need no second approval, while
whatever the model adds to it does.
"""

import json
from pathlib import PurePosixPath

from sqlalchemy.orm import Session

from src.assistant import sessions, workspace
from src.assistant.tools import TOOLS, Tool, ToolContext
from src.auth.constants import Role
from src.auth.models import User

OFFERED = (
    "A card with a Start button is shown to the user, who records {what} and saves it there. "
    "Nothing was started. When it is saved, a message of the user names the file in your "
    "workspace. Say in one sentence that they can start, and end your answer here."
)


def _name(path) -> str:
    """The repo-relative path of the test to record, with its ending."""
    rel = PurePosixPath(str(path or "flows/recording").strip().replace("\\", "/"))
    return (rel if rel.suffix == ".robot" else rel.with_name(f"{rel.name}.robot")).as_posix()


def save(db: Session, user: User, conversation_id: int, repo_id: int, path: str, flow: dict) -> str:
    """Write a recorded flow as a test (and its selectors beside it) into the workspace;
    its path there, with a number when the name is taken. ValueError with the reason."""
    from src.recording.robot_emit import emit_robot
    from src.recording.selector_schema import RecordedFlow, validate_schema_version

    repo = sessions._repo(db, user, repo_id, Role.EDITOR)
    try:
        validate_schema_version(flow)
        parsed = RecordedFlow.model_validate(flow)
    except Exception as e:
        raise ValueError(f"This is no recording: {str(e)[:300]}") from None
    if not parsed.commands:
        raise ValueError("Nothing was recorded.")
    home = workspace._open(repo, conversation_id)
    first = PurePosixPath(_name(path))
    rel, n = first, 1
    while workspace._path(home / "work", rel.as_posix()).exists():
        n += 1
        rel = first.with_name(f"{first.stem}-{n}.robot")
    text = emit_robot(parsed)
    aside = json.dumps(parsed.model_dump(mode="json"), ensure_ascii=False, indent=2)
    for name, content in ((rel, text), (rel.with_suffix(".rbs.json"), aside)):
        for top in ("work", workspace.RECORDED):
            (home / top).mkdir(exist_ok=True)
            target = workspace._path(home / top, name.as_posix())
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content, encoding="utf-8", newline="")
    return rel.as_posix()


def _offer(args: dict, ctx: ToolContext) -> str:
    sessions._repo(ctx.db, ctx.user, args.get("repo_id"), Role.EDITOR)
    kind, what = args.get("kind"), str(args.get("open") or "").strip()
    if kind == "web":
        if what and not what.lower().startswith(("http://", "https://")):
            raise ValueError("open must be the http(s) address the recording begins at")
    elif kind == "desktop":
        if why := sessions._engine(sessions.DESKTOP).recording_refusal():
            raise ValueError(why)
    else:
        raise ValueError("kind must be 'web' or 'desktop'")
    workspace._path(
        workspace.directory(ctx.conversation.id, args["repo_id"]), _name(args.get("path"))
    )
    return OFFERED.format(what=what or "the flow")


TOOLS["offer_recording"] = Tool(
    "offer_recording",
    "Offer the user to record a test by doing it once: a web page in a browser window "
    "(kind 'web'), or a Windows program on this computer ('desktop'). Use it when the user "
    "wants to record, or wants to show you a flow. It starts nothing: the user starts, does "
    "and saves it on a card in this conversation; the test then lies in your workspace.",
    {
        "type": "object",
        "properties": {
            "repo_id": {"type": "integer", "description": "The repository the test is for"},
            "kind": {"type": "string", "enum": ["web", "desktop"]},
            "open": {
                "type": "string",
                "description": "web: the address to begin at; desktop: the program, e.g. "
                "notepad.exe or its full path",
            },
            "path": {
                "type": "string",
                "description": "The test's file, e.g. flows/login.robot",
            },
        },
        "required": ["repo_id", "kind"],
    },
    _offer,
    sessions.offered,
)
