"""Self-healing suggestions for the failure digest, and applying confirmed ones.

A run whose tests opt in with `Heal *` keywords (RoboScopeHeal library) leaves
`heal_audit.jsonl` next to output.xml: one JSON record per swapped selector.
This module reads it, classifies each swap against the run's test results and
locates the `Heal <Keyword>` call it came from in the run's suite and resource
files.

Invariants (SH-2, see CLAUDE.md):
- confirmed: every test that recorded the swap passed. Only these get a diff
  and only these are ever written, and only by `apply`, which the CLI calls on
  an explicit per-call flag after a run, never during one.
- suspect: a test that recorded the swap failed. Shown, never applied.
- A swap is written only where exactly one `Heal <Keyword>` call has the
  original selector as its literal first argument; anything else is reported.

ponytail: duplicates the audit reading of `RoboScopeHeal.heal_report` and the
line patching of the server's apply-heal endpoint, because the CLI must not
import the server and the heal library is not on PyPI. Remove when both use a
shared core.
"""

import json
import os
import re
import tempfile
from datetime import datetime
from pathlib import Path

from robot.api import get_model, get_resource_model
from robot.api.parsing import ModelVisitor, Token
from robot.errors import DataError
from robot.utils import normalize, unescape

AUDIT = "heal_audit.jsonl"
MAX_HEALS = 10
WIDTH = 120


def collect(output_xml, result):
    """Heal suggestions of the run in `result`, or None when it recorded none."""
    audit = Path(output_xml).parent / AUDIT
    if not audit.is_file():
        return None
    # Robot Framework writes naive local times: right when the CLI runs where the run ran.
    started, ended = (
        t.astimezone() if t else None for t in (result.suite.start_time, result.suite.end_time)
    )
    tests = {}
    for test in result.suite.all_tests:
        tests.setdefault(test.name, []).append(test)
    groups = {}
    for record in _records(audit):
        if not (started and ended and started <= record["timestamp"] <= ended):
            continue  # written by another run into the same output directory
        key = (record["keyword"], record["original_selector"], record["healed_selector"])
        entry = groups.setdefault(
            key,
            {
                "tests": [],
                "keyword": key[0],
                "original": key[1],
                "healed": key[2],
                "confidence": record["confidence"],
                "source": record["source"],
                "statuses": set(),
                "names": set(),
            },
        )
        entry["names"].add(record["test_name"])
        for test in tests.get(record["test_name"], []):
            entry["tests"].append(test.full_name)
            entry["statuses"].add(test.status)
        if record["test_name"] not in tests:
            entry["statuses"].add("UNKNOWN")
    entries = list(groups.values())
    files = _files(result)
    for entry in entries:
        statuses = entry.pop("statuses")
        entry["tests"] = list(dict.fromkeys(entry["tests"]))
        entry["outcome"] = (
            "suspect"
            if "FAIL" in statuses
            else "confirmed"
            if statuses == {"PASS"}
            else "unconfirmed"
        )
        _locate(entry, files)
    _drop_conflicts(entries)
    return {
        "audit": str(audit),
        "confirmed": sum(e["outcome"] == "confirmed" for e in entries),
        "suspect": sum(e["outcome"] == "suspect" for e in entries),
        "entries": entries,  # all of them, so `apply` sees every one; see `trim`
        "omitted": 0,
    }


def _records(audit):
    for line in audit.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            record = json.loads(line)
            record["timestamp"] = datetime.fromisoformat(record["timestamp"])
            record["confidence"] = float(record.get("confidence", 0))
            if record["timestamp"].tzinfo is None:
                continue
            if not all(
                isinstance(record.get(k), str) and record[k]
                for k in ("test_name", "keyword", "original_selector", "healed_selector")
            ):
                continue
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
        record.setdefault("source", "")
        yield record


def _files(result):
    """Suite files of the run and the resource files they import, recursively."""
    suites, todo = [result.suite], []
    while suites:
        suite = suites.pop()
        suites.extend(suite.suites)
        if suite.source and suite.source.is_file():
            todo.append(suite.source)
    seen = {}
    while todo:
        path = todo.pop().resolve()
        if path in seen:
            continue
        try:
            model = (get_model if path.suffix == ".robot" else get_resource_model)(path)
        except DataError:
            continue
        calls = _Calls()
        calls.visit(model)
        seen[path] = calls.found
        for name in calls.resources:
            name = name.replace("${CURDIR}", str(path.parent))
            candidate = path.parent / name  # an absolute name replaces the parent
            if "{" not in name and candidate.is_file():
                todo.append(candidate)
    return seen


class _Calls(ModelVisitor):
    def __init__(self):
        self.found = []  # (keyword, first argument token, enclosing test case or None)
        self.resources = []
        self.test = None

    def visit_TestCase(self, node):
        self.test = node.name
        self.generic_visit(node)
        self.test = None

    def visit_ResourceImport(self, node):
        if node.name:
            self.resources.append(node.name)

    def visit_KeywordCall(self, node):
        arg = node.get_token(Token.ARGUMENT)
        if node.keyword and arg is not None:
            self.found.append((normalize(node.keyword), arg, self.test))


def _locate(entry, files):
    """Set file, line and, for a confirmed heal, the line before and after."""
    names = {
        normalize(f"Heal {entry['keyword']}"),
        normalize(f"RoboScopeHeal.Heal {entry['keyword']}"),
    }
    tests = entry.pop("names")

    def hits(selector):
        return [
            (path, token)
            for path, calls in files.items()
            for name, token, test in calls
            # a call written in a test case counts only in a test that recorded the heal
            if name in names and unescape(token.value) == selector and test in (None, *tests)
        ]

    entry.update(file=None, line=None, before=None, after=None, reason=None)
    found = hits(entry["original"])
    if len(found) != 1:
        if not found and len(done := hits(entry["healed"])) == 1:
            path, token = done[0]
            entry.update(file=str(path), line=token.lineno, reason="already applied")
        else:
            entry["reason"] = f"{len(found)} matching lines" if found else "line not found"
        return
    path, token = found[0]
    entry.update(file=str(path), line=token.lineno)
    if entry["outcome"] != "confirmed":
        return
    value = _escape(entry["healed"])
    if value is None:
        entry["reason"] = "selector needs manual escaping"
        return
    line = path.read_text(encoding="utf-8").splitlines()[token.lineno - 1]
    start = token.col_offset
    if line[start : start + len(token.value)] != token.value:
        entry["reason"] = "line not found"
        return
    entry["before"] = line
    entry["after"] = line[:start] + value + line[start + len(token.value) :]


def _drop_conflicts(entries):
    """Different swaps for the same call, confirmed or not: apply none of them."""
    seen = {}
    for entry in entries:
        if entry["file"] and entry["reason"] is None:
            seen.setdefault((entry["file"], entry["line"]), []).append(entry)
    for same in seen.values():
        if len(same) > 1:
            for entry in same:
                entry.update(before=None, after=None, reason="conflicting heals")


def _escape(value):
    """`value` as a Robot Framework argument cell, or None when that needs judgement."""
    if value != value.strip() or "  " in value or "\t" in value or "\n" in value:
        return None
    value = re.sub(r"([$@&%]\{)", r"\\\1", value.replace("\\", "\\\\"))
    return "\\" + value if value.startswith("#") else value


def apply(heals):
    """Write the confirmed heals that have a diff. Returns the applied entries."""
    applied = []
    by_file = {}
    for entry in heals["entries"]:
        if entry["outcome"] == "confirmed" and entry["after"] is not None:
            by_file.setdefault(entry["file"], []).append(entry)
    for file, entries in by_file.items():
        path = Path(file)
        text = path.read_text(encoding="utf-8")
        lines = text.splitlines(keepends=True)
        for entry in entries:
            old = lines[entry["line"] - 1]
            body = old.rstrip("\r\n")
            if body != entry["before"]:
                entry["reason"] = "line changed"
                continue
            lines[entry["line"] - 1] = entry["after"] + old[len(body) :]
            applied.append(entry)
        if any(e in applied for e in entries):
            _write(path, "".join(lines))
    return applied


def _write(path, text):
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as f:
            f.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


def trim(heals):
    """Bound the entries for output: at most MAX_HEALS, the rest counted."""
    heals["omitted"] = len(heals["entries"][MAX_HEALS:])
    heals["entries"] = heals["entries"][:MAX_HEALS]


def render(heals, where, clip):
    """Text lines of `heals`. `where(file, line)` formats a location, `clip` a line."""
    out = [f"heals: {heals['confirmed']} confirmed, {heals['suspect']} suspect"]
    if any(e["after"] is not None for e in heals["entries"]):
        out[0] += "; write the confirmed diffs with --apply-heals"
    out.append(f"heal audit: {heals['audit']}")
    for i, e in enumerate(heals["entries"], 1):
        at = where(e["file"], e["line"]) + "  " if e["file"] else ""
        test = e["tests"][0] if e["tests"] else "?"
        if e["after"] is not None:
            out.append(
                clip(f"[h{i}] confirmed  {at}{test}  ({e['confidence']} {e['source']})", WIDTH)
            )
            out.append(clip("-" + e["before"], WIDTH))
            out.append(clip("+" + e["after"], WIDTH))
            continue
        reason = e["reason"]
        if reason and e["outcome"] == "confirmed" and reason != "already applied":
            reason = f"not applicable: {reason}"
        note = {"suspect": "test failed, never applied", "unconfirmed": "test did not pass"}
        note = "; ".join(filter(None, [note.get(e["outcome"]), reason]))
        swap = f"{e['keyword']}  {e['original']} -> {e['healed']}"
        out.append(clip(f"[h{i}] {e['outcome']}  {at}{test}", WIDTH))
        out.append(clip(f"    {swap}  {note}", WIDTH))
    if heals["omitted"]:
        out.append(f"+{heals['omitted']} more heals not shown")
    return out
