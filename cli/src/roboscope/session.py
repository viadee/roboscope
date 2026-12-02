"""`roboscope session start|list|close` and `roboscope step`.

Each session is one engine process; its handle lives in `<state>/sessions/<name>.json`,
so separate CLI calls find it again. `state` is the harness's state directory,
`<root>/.roboscope` unless given; `root` is the project directory (the target map, the
engine's working directory). The CLI passes its own directory and `os.environ`; the
library functions (`start`, `close`, `list_sessions`, `live_handle`, `step`, `execute`,
`probe`) read neither. What a handle contains is the engine's business
(`roboscope.engine`).

The functions return data unmasked, as `(data, text)` where they answer a command: the
caller masks what it shows (the CLI through `masking.install`). Files they write (observer
artifacts, the engine log) are masked with the session's secret values.
"""

import argparse
import importlib
import json
import os
import re
import sys
from pathlib import Path

from roboscope import database, masking, targets

BUDGET = 300  # characters of a return value or error message that reach the agent
_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")


def register(commands):
    as_json = argparse.ArgumentParser(add_help=False)
    as_json.add_argument("--json", action="store_true", help="print JSON instead of text")

    session = commands.add_parser("session", help="start, list and close sessions")
    actions = session.add_subparsers(dest="action", required=True)
    for action, command, text in [
        ("start", _start, "start a session, or replace its engine if that has gone stale"),
        ("close", _close, "close a session and release its connections"),
    ]:
        p = actions.add_parser(action, help=text, parents=[as_json])
        p.add_argument("name", nargs="?", default="default", type=session_name)
        p.set_defaults(func=run, command=command)
    p = actions.add_parser("list", help="list sessions", parents=[as_json])
    p.set_defaults(func=run, command=_list)

    step = commands.add_parser(
        "step",
        help="execute one Robot Framework keyword in a session",
        parents=[as_json],
        description=(
            "Put `--` before arguments that start with a dash. Pass a secret by name as "
            "%{NAME} (Browser's Fill Secret: %NAME); the session must be started with NAME in "
            "its environment, and the value is masked as *** in every output. "
            "DatabaseLibrary's Query prints the row count and the first rows; a statement "
            "that writes needs `writes = true` for its target in targets.toml."
        ),
    )
    step.add_argument("--session", default="default", type=session_name)
    step.add_argument("keyword")
    step.add_argument("args", nargs="*")
    step.set_defaults(func=run, command=_step)


def session_name(value):
    if not _NAME.fullmatch(value):
        raise argparse.ArgumentTypeError(f"invalid session name {value!r}")
    return value


def _engine():
    # The tests swap the engine for a stand-in here; nothing else knows about rf-mcp.
    return importlib.import_module(os.environ.get("ROBOSCOPE_ENGINE", "roboscope.engine"))


class Refused(Exception):
    pass


# --- commands: the CLI's defaults are its own directory and environment ------------


def _start(args, engine):
    return start(args.name, engine, root=Path(), env=os.environ)


def _close(args, engine):
    return close(args.name, engine, root=Path())


def _list(args, engine):
    return list_sessions(engine, root=Path())


def _step(args, engine):
    handle = live_handle(args.session, engine, root=Path(), env=os.environ)
    return step(engine, handle, args.keyword, args.args)


# --- library -----------------------------------------------------------------------


def _sessions(root, state):
    return (Path(root) / ".roboscope" if state is None else Path(state)) / "sessions"


def _path(name, sessions):
    if not _NAME.fullmatch(name):  # a name becomes a file name
        raise Refused(f"invalid session name {name!r}")
    return sessions / f"{name}.json"


def _record(name, sessions):
    path = _path(name, sessions)
    if not path.exists():
        raise Refused(f"no session '{name}'. Run: roboscope session start {name}")
    return json.loads(path.read_text())


def start(name, engine, *, root, env, python=sys.executable, state=None, secrets=None):
    """Start session `name` for the project in `root`, or replace its engine if that has
    gone stale; `(data, text)`. The engine runs on the interpreter `python` in `root`, with
    the environment mapping `env`. `secrets` are the values its log masks; by default the
    values `env` holds under the names the target map declares (`masking.values`)."""
    sessions = _sessions(root, state)
    path = _path(name, sessions)
    old = _record(name, sessions) if path.exists() else None
    if old and engine.alive(old):
        return {"session": name, "status": "running"}, f"{name} running"
    sessions.mkdir(parents=True, exist_ok=True)
    (sessions.parent / ".gitignore").write_text("*\n")  # all of .roboscope/ stays out of git
    if secrets is None:
        secrets = masking.values(root, env)
    handle = engine.start(
        name, sessions / f"{name}.log", env=env, python=python, cwd=root, secret_values=secrets
    )
    # The engine resolves %{NAME} from this environment; steps must be able to mask it.
    path.write_text(json.dumps({**handle, "secrets": masking.available(root, env)}))
    if old:
        text = f"{name} restarted (stale engine replaced)"
        return {"session": name, "status": "restarted"}, text
    return {"session": name, "status": "started"}, f"{name} started"


def close(name, engine, *, root, state=None):
    """Close session `name` and release its connections; `(data, text)`."""
    sessions = _sessions(root, state)
    handle = _record(name, sessions)
    if engine.alive(handle):
        engine.stop(handle)
    (sessions / f"{name}.json").unlink()
    (sessions / f"{name}.log").unlink(missing_ok=True)
    return {"session": name, "status": "closed"}, f"{name} closed"


def list_sessions(engine, *, root, state=None):
    """Every session with its status, running or stale; `(rows, text)`."""
    rows = [
        {
            "session": p.stem,
            "status": "running" if engine.alive(json.loads(p.read_text())) else "stale",
        }
        for p in sorted(_sessions(root, state).glob("*.json"))
    ]
    text = "\n".join(f"{r['session']}  {r['status']}" for r in rows) or "no sessions"
    return rows, text


def live_handle(name, engine, *, root, env, state=None, secrets=None):
    """The handle of running session `name`, for `step`, `execute`, `probe` and the
    observers. `env` is the environment the caller would start the session with now: a
    secret the session started with must still be set in it. `secrets` are the values
    the observers mask in the files they write; by default as in `start`."""
    sessions = _sessions(root, state)
    handle = _record(name, sessions)
    if not engine.alive(handle):
        raise Refused(
            f"session '{name}' is stale (its engine is not running). "
            f"Run: roboscope session start {name}"
        )
    if missing := sorted(set(handle.get("secrets", [])) - set(masking.available(root, env))):
        raise Refused(
            f"secret {', '.join(missing)} was set when session '{name}' started but "
            "is not declared and set here, so its value cannot be masked"
        )
    if secrets is None:
        secrets = masking.values(root, env)
    where = {"root": Path(root), "state": sessions.parent, "secret_values": frozenset(secrets)}
    return {**handle, "session": name, **where}


def step(engine, handle, keyword, args):
    """`roboscope step`: one keyword in the session behind the guard rails, its result
    shortened to the budget; `(data, text)`, data["status"] PASS or FAIL."""
    if database.is_query(keyword):
        return database.query_step(engine, handle, keyword, args)
    result = execute(engine, handle, keyword, args)
    if result["status"] == "PASS":
        out = result["output"]
        if out is None:
            return {"status": "PASS", "output": None}, "PASS"
        out = _shorten(out, result["length"])
        return {"status": "PASS", "output": out}, f"PASS  {out}"
    error = _shorten(result["error"], len(result["error"]))
    return {"status": "FAIL", "error": error}, f"FAIL  {error}"


def execute(engine, handle, keyword, args, assign=None):
    """Run one keyword in a session behind the target guard rail (`roboscope.targets`).

    Every keyword the CLI runs in a session goes through here (or `probe`), never
    `engine.step` directly; a refusal raises `targets.Refused`, which `run` reports.
    """
    return _guarded(engine, handle, keyword, args, args, assign)


def probe(engine, handle, locator, script, *args):
    """`Evaluate JavaScript` with `locator` on the already-open page. A locator is matched
    on the page, never visited, so a URL in its text (a link's name) is not checked as an
    address; the script and the other arguments are. Only the observer calls this with
    candidate locators it synthesised; `roboscope step` always goes through `execute`."""
    keyword = "Evaluate JavaScript"
    targets.check_variables(locator)
    return _guarded(engine, handle, keyword, [locator, script, *args], [script, *args])


def _guarded(engine, handle, keyword, args, checked, assign=None):
    def resolve(arg):
        r = engine.step(handle, "Replace Variables", [arg])
        if r["status"] != "PASS":
            return None
        if r["length"] > len(r["output"] or ""):
            raise targets.Refused(
                f"an argument is {r['length']} characters long once resolved, too long to "
                "check for addresses. Stop and ask the user."
            )
        return r["output"]

    targets.check_step(keyword, checked, resolve, handle["root"])
    connection = database.check_step(keyword, checked, resolve, handle, handle["root"])
    result = engine.step(handle, keyword, args, assign)
    if connection and result["status"] == "PASS":
        _remember(handle, "databases", {**handle.get("databases", {}), **connection})
    return result


def _remember(handle, key, value):
    """Keep `value` in the session's record for as long as its engine lives."""
    handle[key] = value
    path = _path(handle["session"], handle["state"] / "sessions")
    path.write_text(json.dumps({**json.loads(path.read_text()), key: value}))


def _shorten(text, full_length):
    if full_length <= BUDGET and len(text) <= BUDGET:
        return text
    return f"{text[:BUDGET]} ... [{full_length} chars]"


def run(args):
    engine = _engine()
    try:
        data, text = args.command(args, engine)
    except (Refused, targets.Refused, engine.EngineError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(json.dumps(data) if args.json else text)
    return 1 if isinstance(data, dict) and data.get("status") == "FAIL" else 0
