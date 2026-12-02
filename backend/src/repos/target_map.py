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
    Raises targets.MapError (nothing written) or FileNotFoundError (no working copy)."""
    path = _safe_resolve(root, str(targets.MAP))
    tables = (
        f"\n[{name}]\n"
        + "".join(f"{k} = {json.dumps(v, ensure_ascii=False)}\n" for k, v in t.items())
        for name, t in new.items()
    )
    text = targets.HEADER + "".join(tables)
    with tempfile.TemporaryDirectory() as check:
        (Path(check) / targets.MAP).write_text(text, encoding="utf-8")
        data = targets.load(check)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=".targets.", delete=False
    ) as f:
        f.write(text)
    try:
        os.replace(f.name, path)
    except OSError:
        os.unlink(f.name)
        raise
    return data
