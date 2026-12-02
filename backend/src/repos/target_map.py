"""The target map (`targets.toml`) of a repository's working copy, read and replaced
through the harness's own loader (`roboscope.targets`), so the server never writes a
map the harness cannot read. The format is the harness's; see that module."""

import json
import os
import tempfile
from pathlib import Path

from roboscope import targets

from src.explorer.service import _safe_resolve


def read(root: str) -> dict | None:
    """The map, or None when there is none. Raises targets.MapError."""
    _safe_resolve(root, str(targets.MAP))  # a link out of the repository: ValueError
    return targets.load(root)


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
