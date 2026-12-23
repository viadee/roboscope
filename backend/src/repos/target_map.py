"""The target map (`targets.toml`) of a repository's working copy, read and replaced
through the harness's own loader (`roboscope.targets`), so the server never writes a
map the harness cannot read. The format is the harness's; see that module."""

import json
import os
import re
import tempfile
from pathlib import Path

from roboscope import targets

from src.explorer.service import _safe_resolve


def read(root: str) -> dict | None:
    """The map, or None when there is none. Raises targets.MapError."""
    _safe_resolve(root, str(targets.MAP))  # a link out of the repository: ValueError
    return targets.load(root)


_WEB = re.compile(r"https?://[^\s'\"<>`$|/\\]+", re.IGNORECASE)
_SAID = re.compile(r"\s*(#|\.\.\.|\[?documentation\b|metadata\b)", re.IGNORECASE)


def opened(root: str, limit: int = 30) -> dict[str, str]:
    """The web addresses the repository's test and resource files name in their
    steps and variables, each with the first file that does: a map must hold them
    all, or it stops the runs that open the missing ones. An address put together
    from variables is not seen."""
    found: dict[str, str] = {}
    for path in sorted(Path(root).rglob("*")):
        rel = path.relative_to(root)
        if path.suffix not in (".robot", ".resource") or any(p[0] == "." for p in rel.parts):
            continue
        try:
            lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError:
            continue
        for line in lines:
            if not _SAID.match(line):
                for url in _WEB.findall(line):
                    found.setdefault(url.lower(), rel.as_posix())
    return dict(list(found.items())[:limit])


_STRINGS = re.compile(r'"(?:[^"\\]|\\.)*"|\'[^\']*\'')


def has_comments(root: str) -> bool:
    """Whether the map has comments of its own (not the generated header), which
    `replace` would drop. ponytail: line scan with one-line strings removed; a `#`
    inside a multi-line string reads as a comment (only an extra warning)."""
    try:
        text = _safe_resolve(root, str(targets.MAP)).read_text(encoding="utf-8")
    except FileNotFoundError:
        return False
    text = text.removeprefix(targets.HEADER)
    return any("#" in _STRINGS.sub("", line) for line in text.splitlines())


def replace(root: str, new: dict[str, dict]) -> dict:
    """Write `new` as the whole map, atomically, once the harness loader accepts it.
    The file is generated: comments in the old one are not kept. Raises
    targets.MapError (nothing written) or FileNotFoundError (no working copy)."""
    path = _safe_resolve(root, str(targets.MAP))
    if not new:
        # An empty map refuses every step that touches a target, and removing the
        # map would lift the run guard: neither is a replacement.
        raise targets.MapError(
            f"a target map needs at least one target; to remove the map, delete {targets.MAP}"
        )
    tables = (
        f"\n[{name}]\n"
        + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in t.items())
        for name, t in new.items()
    )
    text = targets.HEADER + "".join(tables)
    with tempfile.TemporaryDirectory() as check:
        (Path(check) / targets.MAP).write_text(text, encoding="utf-8")
        data = targets.load(check)
    try:
        mode = path.stat().st_mode & 0o777
    except FileNotFoundError:
        mode = 0o644  # not os.umask(): reading it sets it, process-wide
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".targets.")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.chmod(tmp, mode)  # mkstemp's 0600 would tighten the user's file
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise
    return data
