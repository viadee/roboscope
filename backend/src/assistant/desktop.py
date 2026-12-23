"""Desktop sessions (ADR-0011): the assistant drives a Windows program on the computer
RoboScope runs on, for the person who sits at it.

The engine of an assistant session (`sessions`) like the harness's own (rf-mcp), which it
wraps: PlatynUI's keywords run in the environment's Python, the same library and the same
selectors a recorded test uses. What this module adds are the limits, since the desktop,
unlike a page in a headless browser, is the user's own:

- It starts only through the user's click, in autonomous building too, and only when that
  click came from a browser on this computer (`here`), like the desktop recorder.
- One at a time on the instance: there is one mouse.
- It drives only the programs the target lists in `programs`, each step held to it by the
  harness (`targets.stays_below`), with a fixed list of keywords (`KEYWORDS`) and no key
  that leaves the program (`_keys`).
- The program is started by the server, never by a command the model wrote.
- What a password field holds is not read (`desktop_look`), and typed only as %{NAME}.
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
from contextvars import ContextVar
from pathlib import Path

from roboscope import session, targets
from roboscope.engine import EngineError  # noqa: F401 - `sessions` catches it by this name
from sqlalchemy.orm import Session

from src.governance.flags import resolve_flag

FLAG = "assistantDesktop"
LIBRARY = "PlatynUI.BareMetal"
LOOK_SECONDS = 30
WINDOW_SECONDS = 15  # a program may take to open its window

# Whether the request that approved an action came from this computer: set by the
# approval endpoints, seen by the endpoint the approval calls (`actions._request`).
here: ContextVar[bool] = ContextVar("assistant_here", default=False)

# Keyword -> the named arguments a step may give (`x`, `y` would leave the element).
_AT = {"activate"}
KEYWORDS: dict[str, tuple[str, set[str]]] = {
    "pointerclick": ("Pointer Click", _AT | {"button"}),
    "pointermulticlick": ("Pointer Multi Click", _AT | {"button", "clicks"}),
    "pointermoveto": ("Pointer Move To", _AT),
    "pointerscroll": ("Pointer Scroll", _AT | {"direction", "ticks"}),
    "keyboardtype": ("Keyboard Type", _AT),
    "focus": ("Focus", _AT),
    "getattributevalue": ("Get Attribute Value", set()),
    "waituntilattributevalue": ("Wait Until Attribute Value", set()),
    "waituntilexists": ("Wait Until Exists", set()),
    "waituntilgone": ("Wait Until Gone", set()),
    "activatewindow": ("Activate Window", set()),
    "closewindow": ("Close Window", set()),
    "maximizewindow": ("Maximize Window", set()),
    "restorewindow": ("Restore Window", set()),
}
START = "startprocess"
_POSITIONAL = {"keyboardtype", "getattributevalue", "waituntilattributevalue"}
_OPERATORS = {"evaluate", "then", "validate"}  # assertion operators that run Python
_NAMED = re.compile(r"([a-z_]+)=(.*)", re.DOTALL)
_SEQUENCE = re.compile(r"(?<!\\)<([^<>]+)>")
_LEAVING = re.compile(
    r"\b(win|windows|meta|super|cmd|command|lwin|rwin)\b|alt.*\b(tab|esc|escape|space)\b"
    r"|(ctrl|control).*\b(esc|escape)\b|(ctrl|control).*alt.*\b(del|delete)\b|printscreen|apps",
    re.IGNORECASE,
)

NOT_HERE = (
    "A session on the desktop drives the mouse and the keyboard of the computer RoboScope runs "
    "on: it starts only from a browser on that computer."
)
OFF = "Sessions on the desktop are switched off on this instance."
KEYWORD = (
    "{keyword} does not run on the desktop. A step there is one of: {all}; Start Process with "
    "the target's program starts it again."
)

# The program this process started, by conversation: ended with its session.
# ponytail: in memory like the task worker; after a restart the program stays open.
_programs: dict[int, subprocess.Popen] = {}


def recording_refusal() -> str | None:
    """Why no Windows program can be recorded or driven on this server, or None. Whether the
    user sits at the computer is only known at their click."""
    import importlib.util

    if not sys.platform.startswith("win"):
        return "Windows programs can be used only where RoboScope runs on Windows."
    if importlib.util.find_spec("platynui_native") is None:
        return "Windows programs need the package platynui-native in RoboScope."
    return None


def refusal(db: Session) -> str | None:
    """Why this instance has no desktop sessions now, or None."""
    return recording_refusal() or (None if resolve_flag(db, FLAG).value else OFF)


def programs(root: Path, target: str) -> list[str]:
    """The programs of a target, as the map names them. ValueError without one."""
    listed = (targets.load(root) or {}).get(target, {}).get("programs", [])
    if not listed:
        raise ValueError(
            f"The target {target!r} lists no programs, so no session on the desktop may start. "
            'Add them to the target map, e.g. programs: ["C:\\\\Program Files\\\\App\\\\app.exe"].'
        )
    return listed


def _launch(conversation_id: int, program: str) -> None:
    path = shutil.which(program.strip().strip('"'))
    if not path:
        raise ValueError(f"There is no program {program!r} on this computer.")
    _close(conversation_id)
    _programs[conversation_id] = subprocess.Popen(  # noqa: S603 - from the map, no shell
        [path], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    )


def _close(conversation_id: int) -> None:
    process = _programs.pop(conversation_id, None)
    if process and process.poll() is None:
        process.kill()  # Windows has no gentle end for it


def bind(handle: dict, conversation_id: int, target: str, listed: list[str]) -> None:
    """Make a started engine a desktop session: PlatynUI imported, the program running."""
    r = step(handle, "Import Library", [LIBRARY])
    if r["status"] != "PASS":
        raise ValueError(
            "The environment cannot import PlatynUI: install the package "
            f"robotframework-platynui in it. {r['error'][:300]}"
        )
    handle |= {"conversation_id": conversation_id, "programs": listed}
    _launch(conversation_id, listed[0])
    if not _look(handle, None, WINDOW_SECONDS)["windows"]:
        # Some programs hand over to one that runs already, or open late.
        raise ValueError(f"{listed[0]} was started but shows no window.")


def _look(handle: dict, shot: Path | None, wait: float = 0) -> dict:
    with tempfile.TemporaryDirectory() as folder:
        asked = {
            "programs": [targets.program_name(p) for p in handle["programs"]],
            "shot": str(shot or Path(folder) / "shot.png"),
            "wait": wait,
        }
        try:
            done = subprocess.run(  # noqa: S603 - the server's own Python
                [sys.executable, "-X", "utf8", "-m", "src.assistant.desktop_look"]
                + [json.dumps(asked)],
                cwd=Path(__file__).parents[2],
                capture_output=True,
                stdin=subprocess.DEVNULL,
                encoding="utf-8",
                timeout=LOOK_SECONDS + wait,
            )
            return json.loads(done.stdout)
        except subprocess.TimeoutExpired:
            raise ValueError(
                "The program did not answer in time (an open drop-down list or a dialog can "
                "block it). Close it, e.g. with Keyboard Type <Escape>, and look again."
            ) from None
        except ValueError:
            raise ValueError(f"The program could not be read: {done.stderr[-300:]}") from None


def observe(handle: dict, shot: Path) -> str:
    seen = _look(handle, shot)
    if not seen["windows"]:
        return "The program shows no window. Start Process with the target's program opens it."
    picture = (
        "A screenshot of the window is shown to the user (not to you)."
        if seen["shot"]
        else "No screenshot could be taken: the computer's screen is locked or disconnected, so "
        "clicks and keys may not arrive either."
    )
    return (
        "The windows of the program, one element per line, below it the selector that finds it "
        f"(use it as it is):\n{seen['text']}\n{picture}"
    )


def prepare(keyword: str, args: list[str]) -> tuple[str, list[str]]:
    """The step as it is run, with the library's name. ValueError for one that is not
    allowed on the desktop. (The element's program is the harness's check.)"""
    name = targets._normal(keyword).removeprefix("platynui.baremetal.")
    if name in targets._builtin_without_targets():
        return keyword, args
    if name not in KEYWORDS:
        listed = ", ".join(k for k, _ in KEYWORDS.values())
        raise ValueError(KEYWORD.format(keyword=keyword, all=listed))
    full, named = KEYWORDS[name]
    if not args:
        raise ValueError(f"{full} needs the selector of an element.")
    for arg in args[1:]:
        given = _NAMED.fullmatch(arg)
        if given and given[1] in named:
            continue
        if name not in _POSITIONAL:
            raise ValueError(
                f"{full} takes here only the selector"
                + (f" and {', '.join(sorted(named))}" if named else "")
                + f", not {arg[:60]!r}."
            )
        if name == "keyboardtype":
            _keys(arg)
        elif arg.strip().lower() in _OPERATORS or arg.startswith(("root=", "query_")):
            raise ValueError(f"The assertion operator {arg!r} is not allowed here.")
    return f"{LIBRARY}.{full}", args


def _keys(text: str) -> None:
    for sequence in _SEQUENCE.findall(text):
        if _LEAVING.search(sequence.replace("+", " ")):
            raise ValueError(f"The keys <{sequence}> leave the program: not allowed.")


def starts(handle: dict, keyword: str, args: list[str]) -> str | None:
    """`Start Process` with a program of the target: the server starts it again, afresh.
    None for any other keyword."""
    if targets._normal(keyword).rsplit(".", 1)[-1] != START:
        return None
    asked = args[0].replace("\\\\", "\\").lower() if len(args) == 1 else ""
    if not re.search(r"[\\/]", asked):  # without a folder: the file's name
        asked = targets.program_name(asked)
    program = next(
        (p for p in handle["programs"]
         if asked in (p.lower(), targets.program_name(p).lower())), None
    )  # fmt: skip
    if program is None:
        raise ValueError(f"Only the target's program may be started: {handle['programs']}.")
    _launch(handle["conversation_id"], program)
    if not _look(handle, None, WINDOW_SECONDS)["windows"]:
        return "FAIL  It was started but shows no window."
    return "PASS  Started afresh; its window is open."


# --- the engine's interface: the harness's own, with the program's end ---------------------


def _inner():
    return session._engine()


def start(*args, **kwargs) -> dict:
    return _inner().start(*args, **kwargs)


def alive(handle: dict) -> bool:
    return _inner().alive(handle)


def step(handle: dict, keyword: str, args: list[str], assign: str | None = None) -> dict:
    return _inner().step(handle, keyword, args, assign)


def stop(handle: dict) -> None:
    _inner().stop(handle)
    if cid := handle.get("conversation_id"):
        _close(cid)


def describe(handle: dict) -> dict:
    return {"runs_in": "desktop", "status": "running"}
