"""`roboscope session start|list|close` and `roboscope step`.

Each session is one engine process; its handle lives in `.roboscope/sessions/<name>.json`
in the working directory, so separate CLI calls find it again. What a handle contains
is the engine's business (`roboscope.engine`).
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
STATE_DIR = Path(".roboscope") / "sessions"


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
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", value):
        raise argparse.ArgumentTypeError(f"invalid session name {value!r}")
    return value


def _engine():
    # The tests swap the engine for a stand-in here; nothing else knows about rf-mcp.
    return importlib.import_module(os.environ.get("ROBOSCOPE_ENGINE", "roboscope.engine"))


class Refused(Exception):
    pass


def _record(name):
    path = STATE_DIR / f"{name}.json"
    if not path.exists():
        raise Refused(f"no session '{name}'. Run: roboscope session start {name}")
    return json.loads(path.read_text())


def _start(args, engine):
    path = STATE_DIR / f"{args.name}.json"
    old = _record(args.name) if path.exists() else None
    if old and engine.alive(old):
        return {"session": args.name, "status": "running"}, f"{args.name} running"
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    (STATE_DIR.parent / ".gitignore").write_text("*\n")  # all of .roboscope/ stays out of git
    handle = engine.start(args.name, STATE_DIR / f"{args.name}.log")
    # The engine resolves %{NAME} from this environment; steps must be able to mask it.
    path.write_text(json.dumps({**handle, "secrets": masking.available()}))
    if old:
        text = f"{args.name} restarted (stale engine replaced)"
        return {"session": args.name, "status": "restarted"}, text
    return {"session": args.name, "status": "started"}, f"{args.name} started"


def _close(args, engine):
    handle = _record(args.name)
    if engine.alive(handle):
        engine.stop(handle)
    (STATE_DIR / f"{args.name}.json").unlink()
    (STATE_DIR / f"{args.name}.log").unlink(missing_ok=True)
    return {"session": args.name, "status": "closed"}, f"{args.name} closed"


def _list(args, engine):
    rows = [
        {
            "session": p.stem,
            "status": "running" if engine.alive(json.loads(p.read_text())) else "stale",
        }
        for p in sorted(STATE_DIR.glob("*.json"))
    ]
    text = "\n".join(f"{r['session']}  {r['status']}" for r in rows) or "no sessions"
    return rows, text


def live_handle(name, engine):
    handle = _record(name)
    if not engine.alive(handle):
        raise Refused(
            f"session '{name}' is stale (its engine is not running). "
            f"Run: roboscope session start {name}"
        )
    if missing := sorted(set(handle.get("secrets", [])) - set(masking.available())):
        raise Refused(
            f"secret {', '.join(missing)} was set when session '{name}' started but "
            "is not declared and set here, so its value cannot be masked"
        )
    return {**handle, "session": name}


def _step(args, engine):
    handle = live_handle(args.session, engine)
    if database.is_query(args.keyword):
        return database.query_step(engine, handle, args.keyword, args.args)
    result = execute(engine, handle, args.keyword, args.args)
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

    targets.check_step(keyword, checked, resolve)
    connection = database.check_step(keyword, checked, resolve, handle)
    result = engine.step(handle, keyword, args, assign)
    if connection and result["status"] == "PASS":
        _remember(handle, "databases", {**handle.get("databases", {}), **connection})
    return result


def _remember(handle, key, value):
    """Keep `value` in the session's record for as long as its engine lives."""
    handle[key] = value
    path = STATE_DIR / f"{handle['session']}.json"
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
