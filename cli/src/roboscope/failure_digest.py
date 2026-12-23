"""Failure digest: a size-bounded summary of the failed tests in an output.xml.

Pure module shared with the server (ADR-0004): it reads only Robot Framework's
own result model and imports nothing from the web server or a database.

Rules, kept simple and deterministic:

- Same cause: two failures share a cause when their failing keyword has the
  same full name and the same arguments and the first line of the failure
  message is the same. The failing keyword is the deepest failed keyword under
  the test, or under the failed suite setup the test inherited.
- Locator: the failing keyword's first argument when it is shaped like a
  locator (`strategy=value`, `strategy:value`, XPath, `#id`, `.class`, `[attr]`,
  a `>>` chain) or appears quoted in the failure message. No library knowledge.
  output.xml keeps arguments as written, so when that argument is a bare
  variable, the callers' arguments (nearest first) are tried by the same test.
- Tokens: approximated as characters / 4. Every rendered line is clipped (see
  WIDTH) so one cause stays near 150 tokens; at most ten causes are written out,
  the rest are counted. JSON carries the same bounded fields.
"""

import json
import re
import sys
from pathlib import Path

from robot.api import ExecutionResult, ResultVisitor
from robot.errors import DataError
from robot.result import Keyword
from robot.utils import unescape

from roboscope import heal_suggestions, server

MAX_CAUSES = 10
MAX_TESTS_NAMED = 4
MAX_CHAIN = 4
MAX_ARGS = 4
MAX_SCREENSHOTS = 3
MAX_ERRORS = 5
MESSAGE_LINES = 2
ARG_CHARS = 60
# Characters per rendered line of one cause. With indentation and newlines a cause
# stays under ~650 characters (~160 tokens) in the worst case; typical is well under.
WIDTH = {
    "error": 150,
    "head": 100,
    "also": 70,
    "chain": 120,
    "locator": 70,
    "message": 80,
    "screenshot": 80,
}

_LOCATOR_SHAPE = re.compile(r"^(\(?//|[#\[]|\.[\w-]|[\w -]+[=:](?!//)\S)|\s>>\s")
_VARIABLE = re.compile(r"^[$@&%]\{.*\}$")
_COVERED = re.compile(r"(<[^>]*>?).*intercepts pointer events")
_IMAGE = re.compile(r'(?:src|href)="([^"]+\.(?:png|jpe?g|gif|webp))"', re.IGNORECASE)


def build(output_xml):
    """Return the failure digest of `output_xml` as a JSON-ready dict."""
    output_xml = Path(output_xml)
    result = ExecutionResult(str(output_xml))
    causes = {}
    for test in result.suite.all_tests:
        if test.failed:
            _add(causes, test, output_xml.parent)
    ordered = list(causes.values())
    for cause in ordered:
        cause["tests"] = cause["tests"][:MAX_TESTS_NAMED]
    shown, hidden = ordered[:MAX_CAUSES], ordered[MAX_CAUSES:]
    log = output_xml.parent / "log.html"
    stats = result.statistics.total
    # Errors outside any test (a library or resource that fails to import, invalid data):
    # robot reports them in output.xml's <errors>, and the tests may still pass.
    errors = [m.message.strip().splitlines()[0] for m in result.errors if m.level == "ERROR"]
    return {
        "tests": stats.total,
        "failed": stats.failed,
        "skipped": stats.skipped,
        "log": str(log) if log.exists() else None,
        "errors": errors[:MAX_ERRORS],
        "causes": shown,
        "omitted": {
            "causes": len(hidden),
            "tests": sum(c["count"] for c in hidden),
            "errors": len(errors[MAX_ERRORS:]),
        },
        "heals": heal_suggestions.collect(output_xml, result),
    }


def _add(causes, test, out_dir):
    origin = test
    chain = _failing_chain(test)
    if not chain:  # inherited a failed suite setup or teardown
        failed = (
            kw
            for suite in _ancestors(test)
            for part in _fixtures(suite)
            for kw in part
            if kw.failed
        )
        origin = next(failed, test)
        chain = [origin, *_failing_chain(origin)] if origin is not test else []
    leaf = chain[-1] if chain else None
    message = test.message
    key = (None, ())
    if leaf is not None:
        message = leaf.message or message
        key = (leaf.full_name, tuple(leaf.args))
    message = message.strip()
    key += (message.splitlines()[0] if message else "",)
    if key in causes:
        causes[key]["count"] += 1
        causes[key]["tests"].append(test.full_name)
        return
    causes[key] = {
        "count": 1,
        "tests": [test.full_name],
        "source": str(test.source) if test.source else None,
        "line": test.lineno,
        "chain": [
            {"name": kw.full_name, "args": [_clip(str(a), ARG_CHARS) for a in kw.args[:MAX_ARGS]]}
            for kw in chain[-MAX_CHAIN:]
        ],
        # e.g. "suite setup of Shop" when the test inherited a suite fixture's failure
        "inherited": (
            f"suite {origin.type.lower()} of {origin.parent.full_name}"
            if origin is not test
            else None
        ),
        "locator": _locator(chain, message),
        "message": _shorten(message),
        "screenshots": _screenshots(origin, out_dir)[:MAX_SCREENSHOTS],
    }


def _failing_chain(item):
    """Keywords from below `item` down to the deepest failed keyword."""
    setup, teardown = _fixtures(item)
    for child in [*setup, *getattr(item, "body", ()), *teardown]:
        if getattr(child, "status", None) == "FAIL":
            below = _failing_chain(child)
            return [child, *below] if isinstance(child, Keyword) else below
    return []


def _fixtures(item):
    """Setup and teardown of `item` as two lists of at most one keyword."""
    # Reading `.setup` on a result item creates an empty one, so ask `has_setup` first.
    return (
        [item.setup] if getattr(item, "has_setup", False) else [],
        [item.teardown] if getattr(item, "has_teardown", False) else [],
    )


def _ancestors(test):
    suite = test.parent
    while suite is not None:
        yield suite
        suite = suite.parent


def _locator(chain, message):
    if not chain or not chain[-1].args:
        return None
    first = str(chain[-1].args[0])
    if not _VARIABLE.match(first):
        return unescape(first) if _looks_like_locator(first, message) else None
    for caller in reversed(chain[:-1]):
        for arg in map(str, caller.args):
            if _looks_like_locator(arg, message):
                return unescape(arg)
    return None


def _looks_like_locator(arg, message):
    value = unescape(arg)
    quoted = f"'{value}'" in message or f'"{value}"' in message
    return bool(quoted or _LOCATOR_SHAPE.search(value))


def _shorten(message):
    lines = [line.strip() for line in message.splitlines() if line.strip()]
    kept = [_clip(line, WIDTH["message"]) for line in lines[:MESSAGE_LINES]]
    # Playwright names what covers the element deep in its call log: without that
    # line the failure reads as a plain timeout.
    if cover := next(filter(None, map(_COVERED.search, lines)), None):
        kept[1:] = [f"{_clip(cover[1], WIDTH['message'] - 27)} intercepts pointer events"]
    if len(lines) > MESSAGE_LINES:
        kept.append(f"(+{len(lines) - MESSAGE_LINES} lines)")
    return kept


class _Screenshots(ResultVisitor):
    def __init__(self):
        self.paths = {}

    def visit_message(self, msg):
        if msg.html:
            self.paths.update(dict.fromkeys(_IMAGE.findall(msg.message)))


def _screenshots(item, out_dir):
    visitor = _Screenshots()
    item.visit(visitor)
    return [p if Path(p).is_absolute() else str(out_dir / p) for p in visitor.paths]


def _display_path(path):
    if path is None:
        return None
    try:
        return Path(path).relative_to(Path.cwd()).as_posix()
    except ValueError:
        return str(path)


def _clip(text, limit):
    return text if len(text) <= limit else text[: limit - 1] + "…"


def _clip_left(text, limit):
    return text if len(text) <= limit else "…" + text[-(limit - 1) :]


def _where(source, line):
    return _clip_left(f"{source}:{line}", 58)


def render(digest):
    """Compact plain text of a digest built by `build`."""
    head = f"{digest['failed']} of {digest['tests']} tests failed"
    if digest["failed"]:
        n = len(digest["causes"]) + digest["omitted"]["causes"]
        head += f", {n} cause{'' if n == 1 else 's'}"
    errors = digest.get("errors", [])  # absent from a server older than this field
    if errors:
        n = len(errors) + digest["omitted"]["errors"]
        head += f", {n} error{'' if n == 1 else 's'}"
    out = [head]
    if digest["log"]:
        out.append(f"log: {digest['log']}")
    out += ["error: " + _clip_left(e, WIDTH["error"]) for e in errors]
    if errors and digest["omitted"]["errors"]:
        out.append(f"+{digest['omitted']['errors']} more errors not shown")
    for i, cause in enumerate(digest["causes"], 1):
        count = f"{cause['count']}x " if cause["count"] > 1 else ""
        where = _where(cause["source"], cause["line"]) + "  " if cause["source"] else ""
        out.append(_clip(f"[{i}] {count}{where}{cause['tests'][0]}", WIDTH["head"]))
        if cause["count"] > 1:
            more = cause["count"] - len(cause["tests"])
            also = ", ".join(cause["tests"][1:]) + (f" +{more}" if more else "")
            out.append("    " + _clip(f"also: {also}", WIDTH["also"]))
        if cause["chain"]:
            chain = " > ".join("  ".join([kw["name"], *kw["args"]]) for kw in cause["chain"])
            if cause["inherited"]:
                chain = f"{cause['inherited']}: {chain}"
            out.append("    " + _clip_left(chain, WIDTH["chain"]))
        if cause["locator"]:
            out.append("    " + _clip(f"locator: {cause['locator']}", WIDTH["locator"]))
        out.extend("    " + line for line in cause["message"])
        if shots := cause["screenshots"]:
            extra = f" +{len(shots) - 1}" if len(shots) > 1 else ""
            out.append("    screenshot: " + _clip_left(shots[0], WIDTH["screenshot"]) + extra)
    if digest["omitted"]["causes"]:
        omitted = digest["omitted"]
        out.append(f"+{omitted['causes']} more causes ({omitted['tests']} tests) not shown")
    if digest["heals"]:
        out.extend(heal_suggestions.render(digest["heals"], _where, _clip))
    return "\n".join(out)


def register(subparsers):
    p = subparsers.add_parser(
        "failures",
        help="failure digest of an existing output.xml",
        description=(
            "Print a failure digest of an output.xml: per cause the test, file and line, "
            "the keyword chain down to the failing keyword, the locator, a shortened "
            "message and paths to log and screenshots. Failures with the same cause are "
            f"grouped; at most {MAX_CAUSES} causes are written out."
        ),
    )
    p.add_argument("output", nargs="?", help="path to output.xml (local mode)")
    p.add_argument(
        "--run",
        type=int,
        metavar="ID",
        help="digest of team run ID from the RoboScope server in ROBOSCOPE_URL, "
        "authenticated with the API token in ROBOSCOPE_TOKEN (server mode)",
    )
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.add_argument(
        "--apply-heals",
        action="store_true",
        help="write confirmed self-healing suggestions into the test files; "
        "suspect ones (their test failed) are never written",
    )
    p.set_defaults(func=_run)


def _run(args):
    if (args.output is None) == (args.run is None):
        print("roboscope failures: give an output.xml or --run ID", file=sys.stderr)
        return 2
    if args.run is not None and args.apply_heals:
        # The server's paths are not this checkout's; its changes reach you through Git.
        print("roboscope failures: --apply-heals works on a local output.xml only", file=sys.stderr)
        return 2
    try:
        digest = (
            server.get(f"runs/{args.run}/failures") if args.run is not None else build(args.output)
        )
    except server.ServerError as err:
        print(f"roboscope failures: {err}", file=sys.stderr)
        return 2
    except (DataError, OSError) as err:
        print(f"roboscope failures: cannot read {args.output}: {err}", file=sys.stderr)
        return 2
    show(digest, args.json, args.apply_heals)
    return 0


def show(digest, as_json=False, apply_heals=False, head=""):
    """Print a digest built by `build` (or fetched from a server), paths relative to here."""
    applied = heal_suggestions.apply(digest["heals"]) if apply_heals and digest["heals"] else []
    for cause in digest["causes"]:  # relative to where the agent stands, not the server
        cause["source"] = _display_path(cause["source"])
    if digest["heals"]:
        heal_suggestions.trim(digest["heals"])
        digest["heals"]["audit"] = _display_path(digest["heals"]["audit"])
        for entry in digest["heals"]["entries"]:
            entry["file"] = _display_path(entry["file"])
    if apply_heals:
        digest["applied"] = [f"{_display_path(e['file'])}:{e['line']}" for e in applied]
    text = json.dumps(digest, ensure_ascii=False) if as_json else head + render(digest)
    if apply_heals and not as_json:
        text += f"\napplied {len(applied)} heals" + "".join(f"\n    {a}" for a in digest["applied"])
    print(text)
