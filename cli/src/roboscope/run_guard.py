"""The whole-run guard: a listener the harness adds to every run it starts.

`run_resolver.build_robot_argv` adds it (`--listener <this file>`) when a spec is
`guarded`; user arguments cannot name, remove or replace it (`--listener` is on the
resolver's deny-list). Robot Framework loads it by path, also in an environment that has
no `roboscope` installed (the server's team environments), so it loads the `roboscope`
package next to this file itself.

Before a library keyword executes, it applies the step guard (`targets.check_step`,
`database.check_step`) to the keyword's arguments as written, resolving plain variables
the way the session's `Replace Variables` does. On a refusal it swaps the keyword's
argument spec for one whose resolution raises a fatal syntax failure: the arguments are
never resolved (no inline Python runs), the keyword's code is never called, TRY/EXCEPT
and the `Run Keyword And ...` wrappers do not catch it, and the remaining tests fail with
"Test execution stopped due to a fatal error." (Robot Framework swallows exceptions raised
in listener methods, so raising here would not stop anything.) Anything the guard cannot
decide is a refusal.

What it does not see, beyond `targets.py`'s list: what a keyword's own code does with
its arguments (a user's Python library that opens an address it builds or reads from a
file), library imports with arguments (`Library  X  url=...`), and anything outside
keywords: inline Python `${{ }}` in a `*** Variables ***` section, which Robot Framework
evaluates before any keyword, and listeners, modifiers and variable files a user adds
(the server's own listeners come after this one). On the server the map is the run
directory's `targets.toml`, so whoever can push can remove it. If Robot Framework cannot
load this file at all, it reports an error and runs unguarded; the file therefore imports
only the standard library and Robot Framework at load time, a failure to load the
`roboscope` modules refuses every library keyword, and on a Robot Framework older than
7.1 (no `start_library_keyword`) the run executes nothing but one failing test.
"""

import importlib.util
import os
import re
import sys

from robot.errors import ExecutionFailed
from robot.libraries.BuiltIn import BuiltIn
from robot.running.arguments import ArgumentSpec
from robot.version import get_version

ROBOT_LISTENER_API_VERSION = 3

_HERE = os.path.dirname(os.path.realpath(__file__))
try:
    _package = sys.modules.get("roboscope")
    if _package is None:
        _spec = importlib.util.spec_from_file_location(
            "roboscope", os.path.join(_HERE, "__init__.py"), submodule_search_locations=[_HERE]
        )
        _package = importlib.util.module_from_spec(_spec)
        sys.modules["roboscope"] = _package
        _spec.loader.exec_module(_package)
    if [os.path.realpath(p) for p in _package.__path__] != [_HERE]:
        raise ImportError(f"another roboscope package is loaded: {list(_package.__path__)}")
    from roboscope import database, targets

    _LOAD_ERROR = None
except Exception as e:  # noqa: BLE001 - every library keyword is refused instead
    _LOAD_ERROR = f"the guard cannot load: {e}"


class _Refusal(ArgumentSpec):
    """Resolving the arguments of a refused keyword ends the run instead."""

    message = ""

    def resolve(self, *args, **kwargs):
        raise ExecutionFailed(self.message, syntax=True, exit=True)


_ROOT = "."  # the map is the run directory's: the harness starts robot there (`run.local`)
_handle = {"databases": {}}  # connections made in this run, as a session remembers them
_connecting = {}
# Before 7.0 there is no start_library_keyword: such a run would pass unguarded.
_TOO_OLD = tuple(map(int, re.findall(r"\d+", get_version())[:2])) < (7, 1)


def start_suite(data, result):
    """On a Robot Framework without the hook the guard needs, the run executes nothing."""
    if _TOO_OLD and data.parent is None:
        data.suites.clear()
        data.tests.clear()
        data.setup = data.teardown = None
        message = f"the harness guard needs Robot Framework 7.1 or newer, not {get_version()}"
        data.tests.create(name="Harness guard").body.create_keyword("BuiltIn.Fail", [message])


def start_library_keyword(data, implementation, result):
    if result.status == "NOT RUN":  # dry run, or a branch that is not taken
        return
    name = f"{implementation.owner.name}.{implementation.name}"
    try:
        if _LOAD_ERROR:
            raise RuntimeError(_LOAD_ERROR)
        args = [str(a) for a in data.args]
        args += [f"{k}={v}" for k, v in (data.named_args or {}).items()]
        if implementation.embedded:  # arguments inside the keyword's name
            args.append(data.name)
        targets.check_step(name, args, _resolve, _ROOT)
        connection = database.check_step(name, args, _resolve, _handle, _ROOT)
        if connection:
            _connecting[id(result)] = connection
    except Exception as e:  # noqa: BLE001 - anything undecided is a refusal
        if _LOAD_ERROR or not isinstance(e, targets.Refused):
            e = f"the guard could not check it: {e}"
        # Two lines: the failure digest keeps both, each cut to its width.
        _refuse(implementation, f"{name} refused by the harness guard:\n{e}")


def end_library_keyword(data, implementation, result):
    connection = _connecting.pop(id(result), None)
    if connection and result.status == "PASS":
        _handle["databases"].update(connection)


def _resolve(arg):
    try:
        return str(BuiltIn().replace_variables(arg))
    except Exception:  # noqa: BLE001 - unresolvable: checked as written, as in a session
        return None


def _refuse(implementation, message):
    refusal = _Refusal()
    refusal.message = message
    implementation.args = refusal
