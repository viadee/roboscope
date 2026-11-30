"""Secret masking: the one place every output of the CLI passes through.

`install()` runs first in `roboscope.cli.main` and replaces stdout and stderr with
streams that mask secret values line by line. Commands print as usual and never need
to know about secrets. `tests/test_masking.py` fails when a module writes past these
streams (raw file descriptors, child processes that inherit them).

Secrets are environment variables. Steps and test files refer to them by name as
`%{NAME}`; Robot Framework resolves that inside the engine, which inherits the
environment of `roboscope session start`.
"""

import io
import json
import os
import re
import sys

MASK = "***"
# Truncation markers of the digests: a cut-off secret must not leak its first or last part.
_CUT = r"(?:…| \.\.\. \[)"


def secret_names():
    """Names of the environment variables that hold secrets.

    ponytail: interim declaration through ROBOSCOPE_SECRETS (comma-separated names);
    the target map (#75) replaces this body and declares the names per target.
    """
    return [n.strip() for n in os.environ.get("ROBOSCOPE_SECRETS", "").split(",") if n.strip()]


def _patterns():
    values = {os.environ.get(name) for name in secret_names()} - {None, ""}
    forms = set()
    for value in values:
        # The value as printed, inside JSON (escaped, with and without ASCII escapes) and repr.
        forms |= {value, json.dumps(value)[1:-1], json.dumps(value, ensure_ascii=False)[1:-1]}
        forms.add(repr(value)[1:-1])
    whole = [re.escape(f) for f in sorted(forms, key=len, reverse=True)]
    cut = []
    for f in forms:
        cut += [re.escape(f[:i]) + f"(?={_CUT})" for i in range(len(f) - 1, 2, -1)]
        cut += [f"(?<=…){re.escape(f[-i:])}" for i in range(len(f) - 1, 2, -1)]
    return re.compile("|".join(whole + cut)) if forms else None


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
    sys.stdout = sys.__stdout__ = _Masked(sys.stdout)
    sys.stderr = sys.__stderr__ = _Masked(sys.stderr)


if __name__ == "__main__":
    # Relay `python -m roboscope.masking LOG`: append stdin to LOG with secrets masked.
    sys.stdin.reconfigure(errors="replace")
    with open(sys.argv[1], "a", encoding="utf-8") as log:
        for line in sys.stdin:
            log.write(mask(line))
            log.flush()
