"""Secret masking: the one place every output of the CLI passes through.

`install()` runs in `roboscope.cli.main` before any command and replaces stdout and
stderr with streams that mask secret values line by line. Commands print as usual and
never need to know about secrets. `tests/test_masking.py` fails when a module writes past
these streams (raw file descriptors, child processes that inherit them).

Secrets are environment variables whose names the target map declares (`secrets` per
target in `targets.toml`, read only through `secret_names()`), and the server API token
(ROBOSCOPE_TOKEN), which the engine never receives. Steps and test files refer
to them by name as `%{NAME}`; Robot Framework resolves that inside the engine, which inherits the
environment of `roboscope session start`.

The library functions of the other modules never read the environment for secrets: their
caller passes the environment (`values`, `available`) or the values themselves
(`mask_values`). The CLI passes its own directory and `os.environ`; `install()` and `mask()`
are that default.
"""

import functools
import io
import json
import os
import re
import sys
from pathlib import Path

from roboscope import server, targets

MASK = "***"
# Where output gets cut (`…`, `...`, ` ... [n chars]`, or just the end of a line): a secret
# cut off by a budget must not leak its first part. A cut at the end of a line counts from
# 4 kept characters, so a line that merely ends like a secret begins stays readable.
# ponytail: a cut in the middle of a line without a marker still shows the kept part (and
# up to 3 characters at a line end); give such a cut a marker.
_MARKER = r"(?=\s*(?:…|\.\.\.))"
_LINE_END = r"(?=\s*$)"


def secret_names(root):
    """Names of the environment variables that hold secrets, as the target map in `root`
    declares them."""
    return targets.secret_names(root)


def values(root, env):
    """The secret values in the mapping `env`: those the target map in `root` names, and
    the server API token, a secret whether or not the target map declares it."""
    names = [*secret_names(root), server.TOKEN_VAR]
    return frozenset({env.get(name) for name in names} - {None, ""})


def _patterns():
    return _compile(values(Path(), os.environ))  # the CLI: its directory and environment


def mask_values(text, values):
    """`text` with the given secret values masked, cut-off forms included. For a caller
    that knows the secrets itself rather than from this environment (the server)."""
    pattern = _compile(frozenset(set(values) - {None, ""}))
    return pattern.sub(MASK, text) if pattern else text


def _forms(values):
    forms = set()
    for value in values:
        # The value as printed, inside JSON (escaped, with and without ASCII escapes) and repr.
        forms |= {value, json.dumps(value)[1:-1], json.dumps(value, ensure_ascii=False)[1:-1]}
        forms.add(repr(value)[1:-1])
    return forms


def whole_values(values):
    """A function masking the given secret values in every printed form, but not their
    cut-off forms, and holding them only as long as the caller holds it (no cache). For a
    caller that masks before it cuts (the server's assistant): the cut-off forms cost a
    regex alternative per prefix and grow too slow for hundreds of secrets."""
    forms = _forms(set(values) - {None, ""})
    if not forms:
        return lambda text: text
    pattern = re.compile("|".join(re.escape(f) for f in sorted(forms, key=len, reverse=True)))
    return lambda text: pattern.sub(MASK, text)


@functools.cache
def _compile(values):
    # ponytail: masks line by line, so a secret containing a newline is not found, and a
    # one- or two-character secret masks those characters everywhere.
    forms = _forms(values)
    whole = [re.escape(f) for f in sorted(forms, key=len, reverse=True)]
    cut = []
    for f in forms:
        for i in range(len(f) - 1, 0, -1):
            cut += [re.escape(f[:i]) + _MARKER, f"(?<=…){re.escape(f[-i:])}"]
            cut += [re.escape(f[:i]) + _LINE_END] if i >= 4 else []
    return re.compile("|".join(whole + cut), re.MULTILINE) if forms else None


def available(root, env):
    """Secret names the target map in `root` declares and `env` sets, so their values can
    be masked."""
    return [n for n in secret_names(root) if env.get(n)]


def mask(text):
    pattern = _patterns()
    return pattern.sub(MASK, text) if pattern else text


class _Masked(io.TextIOBase):
    """Text stream that masks whole lines before they reach the real stream."""

    def __init__(self, stream):
        self._stream, self._pending = stream, ""

    def write(self, text):
        head, newline, self._pending = (self._pending + text).rpartition("\n")
        if newline:
            self._stream.write(mask(head + newline))
            self._stream.flush()
        return len(text)

    def flush(self):
        if self._pending:
            self._stream.write(mask(self._pending))
            self._pending = ""
        self._stream.flush()

    @property
    def encoding(self):
        return self._stream.encoding

    def isatty(self):
        return self._stream.isatty()


def install():
    if isinstance(sys.stdout, _Masked):
        return
    # Piped output on Windows has the system code page: it cannot hold every character a
    # test or page contains (the command crashed), and agents read UTF-8.
    if sys.platform == "win32" and "PYTHONIOENCODING" not in os.environ:
        for stream in (sys.stdout, sys.stderr):
            if hasattr(stream, "reconfigure"):
                stream.reconfigure(encoding="utf-8")
    sys.stdout = sys.__stdout__ = _Masked(sys.stdout)
    sys.stderr = sys.__stderr__ = _Masked(sys.stderr)


RELAY_VALUES = "ROBOSCOPE_MASK_VALUES"  # the relay's own environment: JSON list of values

if __name__ == "__main__":
    # Relay `python -m roboscope.masking LOG`: append stdin to LOG with secrets masked: those
    # of its environment the target map in its directory names (read per line, as `mask`),
    # and the values its starter (`engine.start`) passed in RELAY_VALUES.
    sys.stdin.reconfigure(errors="replace")
    given = frozenset(json.loads(os.environ.get(RELAY_VALUES, "[]")))
    with open(sys.argv[1], "a", encoding="utf-8") as log:
        for line in sys.stdin:
            pattern = _compile(values(Path(), os.environ) | given)
            log.write(pattern.sub(MASK, line) if pattern else line)
            log.flush()
