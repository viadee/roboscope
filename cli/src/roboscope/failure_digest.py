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
- Tokens: approximated as characters / 4. Every rendered line is clipped so one
  cause stays near 150 tokens (600 characters); at most ten causes are written
  out, the rest are counted.
"""

import json
import re
import sys
from pathlib import Path

from robot.api import ExecutionResult, ResultVisitor
from robot.errors import DataError
from robot.result import Keyword
from robot.utils import unescape

MAX_CAUSES = 10
MAX_TESTS_NAMED = 4
MAX_CHAIN = 4
MAX_ARGS = 4
MAX_SCREENSHOTS = 3
MESSAGE_LINES = 2
ARG_CHARS = 60
LINE_CHARS = 110

_LOCATOR_SHAPE = re.compile(r"^(\(?//|[#\[]|\.[\w-]|[\w -]+[=:](?!//)\S)|\s>>\s")
_VARIABLE = re.compile(r"^[$@&%]\{.*\}$")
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
    return {
        "tests": stats.total,
        "failed": stats.failed,
        "log": str(log) if log.exists() else None,
        "causes": shown,
        "omitted": {"causes": len(hidden), "tests": sum(c["count"] for c in hidden)},
    }


def _add(causes, test, out_dir):
    origin = test
    chain = _failing_chain(test)
    if not chain:  # inherited a failed suite setup
        for suite in _ancestors(test):
            if suite.setup.failed:
                origin = suite.setup
                chain = [suite.setup, *_failing_chain(suite.setup)]
                break
    leaf = chain[-1] if chain else None
    message = (leaf.message if leaf is not None and leaf.message else test.message).strip()
    first_line = message.splitlines()[0] if message else ""
    key = (
        (leaf.full_name, tuple(leaf.args), first_line)
        if leaf is not None
        else (None, (), first_line)
    )
    if key in causes:
        causes[key]["count"] += 1
        causes[key]["tests"].append(test.full_name)
        return
    causes[key] = {
        "count": 1,
        "tests": [test.full_name],
        "source": _display_path(test.source),
        "line": test.lineno,
        "chain": [
            {"name": kw.full_name, "args": [_clip(str(a), ARG_CHARS) for a in kw.args]}
            for kw in chain[-MAX_CHAIN:]
        ],
        "suite_setup": origin.parent.full_name if origin is not test else None,
        "locator": _locator(chain, message),
        "message": _shorten(message),
        "screenshots": _screenshots(origin, out_dir),
    }


def _failing_chain(item):
    """Keywords from below `item` down to the deepest failed keyword."""
    # Reading `.setup` on a result item creates an empty one, so ask `has_setup` first.
    setup = [item.setup] if getattr(item, "has_setup", False) else []
    teardown = [item.teardown] if getattr(item, "has_teardown", False) else []
    for child in [*setup, *getattr(item, "body", ()), *teardown]:
        if getattr(child, "status", None) == "FAIL":
            below = _failing_chain(child)
            return [child, *below] if isinstance(child, Keyword) else below
    return []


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
    kept = [_clip(line, LINE_CHARS) for line in lines[:MESSAGE_LINES]]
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
        return str(Path(path).relative_to(Path.cwd()))
    except ValueError:
        return str(path)


def _clip(text, limit):
    return text if len(text) <= limit else text[: limit - 1] + "…"


def render(digest):
    """Compact plain text of a digest built by `build`."""
    head = f"{digest['failed']} of {digest['tests']} tests failed"
    if digest["failed"]:
        n = len(digest["causes"]) + digest["omitted"]["causes"]
        head += f", {n} cause{'' if n == 1 else 's'}"
    out = [head]
    if digest["log"]:
        out.append(f"log: {digest['log']}")
    for i, cause in enumerate(digest["causes"], 1):
        count = f"{cause['count']}x " if cause["count"] > 1 else ""
        where = f"{cause['source']}:{cause['line']}" if cause["source"] else ""
        out.append(_clip(f"[{i}] {count}{cause['tests'][0]}  {where}", LINE_CHARS + 40))
        if cause["count"] > 1:
            more = cause["count"] - len(cause["tests"])
            also = ", ".join(cause["tests"][1:]) + (f" +{more}" if more else "")
            out.append("    " + _clip(f"also: {also}", LINE_CHARS))
        if cause["chain"]:
            chain = " > ".join(
                "  ".join([kw["name"], *kw["args"][:MAX_ARGS]]) for kw in cause["chain"]
            )
            if cause["suite_setup"]:
                chain = f"suite setup of {cause['suite_setup']}: {chain}"
            out.append("    " + _clip_left(chain, LINE_CHARS + 40))
        if cause["locator"]:
            out.append("    " + _clip(f"locator: {cause['locator']}", LINE_CHARS))
        out.extend("    " + line for line in cause["message"])
        if cause["screenshots"]:
            shots = cause["screenshots"]
            extra = f" +{len(shots) - MAX_SCREENSHOTS}" if len(shots) > MAX_SCREENSHOTS else ""
            out.append(f"    screenshots: {', '.join(shots[:MAX_SCREENSHOTS])}{extra}")
    if digest["omitted"]["causes"]:
        o = digest["omitted"]
        out.append(f"+{o['causes']} more causes ({o['tests']} tests) not shown")
    return "\n".join(out)


def _clip_left(text, limit):
    return text if len(text) <= limit else "…" + text[-(limit - 1) :]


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
    p.add_argument("output", help="path to output.xml")
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.set_defaults(run=_run)


def _run(args):
    try:
        digest = build(args.output)
    except (DataError, OSError) as err:
        print(f"roboscope failures: cannot read {args.output}: {err}", file=sys.stderr)
        return 2
    print(json.dumps(digest, ensure_ascii=False) if args.json else render(digest))
    return 0
