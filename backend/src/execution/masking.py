"""A run's secret values masked in its artifacts and its live output (#107).

Which secrets: the values of the run's environment variables marked secret, from
four characters on (as in the assistant's masking). Masking happens at rest, once,
when the run ends (`mask_output_dir`), before the report is parsed, so the
database only ever stores masked results; and on the way out (`masker` +
`mask_json`) for whatever was stored before, or before a variable became secret.

Screenshots and other binary files are not masked: a secret shown in an image
stays in the image.
"""

import html
import logging
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from xml.sax.saxutils import escape

from defusedxml import ElementTree
from roboscope.masking import whole_values
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.assistant.masking import MIN_SECRET_CHARS

logger = logging.getLogger("roboscope.execution.masking")

Masker = Callable[[str], str]


def secret_values(db: Session, environment_id: int | None) -> list[str]:
    """Plaintext values of the environment's `is_secret` variables, long enough to mask."""
    if environment_id is None:
        return []
    from src.environments.models import EnvironmentVariable
    from src.environments.service import decrypt_variable_value

    rows = db.scalars(
        select(EnvironmentVariable).where(
            EnvironmentVariable.environment_id == environment_id,
            EnvironmentVariable.is_secret.is_(True),
        )
    )
    values = [decrypt_variable_value(v) for v in rows]
    return [v for v in values if v and len(v) >= MIN_SECRET_CHARS]


def masker(values: list[str]) -> Masker:
    """Masks the values as printed, JSON-escaped, and XML/HTML-escaped (a stored
    output.xml or log.html holds them escaped)."""
    forms = {f for v in values for f in (v, escape(v), escape(v, {'"': "&quot;"}), html.escape(v))}
    return whole_values(forms)


def run_masker(db: Session, environment_id: int | None) -> Masker:
    return masker(secret_values(db, environment_id))


def mask_json(value, mask: Masker):
    """Every string in a JSON-shaped value masked (keys stay as they are)."""
    if isinstance(value, str):
        return mask(value)
    if isinstance(value, dict):
        return {k: mask_json(v, mask) for k, v in value.items()}
    if isinstance(value, list):
        return [mask_json(v, mask) for v in value]
    return value


def mask_bytes(data: bytes, mask: Masker) -> bytes:
    """A file's bytes with the secrets masked if it is UTF-8 text; else as they are."""
    try:
        return mask(data.decode("utf-8")).encode("utf-8")
    except UnicodeDecodeError:
        return data


def _replace(path: Path, data: bytes) -> None:
    # Write beside and rename: needs only the directory writable, so a file a
    # container wrote as another user is replaced too.
    tmp = path.with_name(f".{path.name}.masking")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def _mask_output_xml(path: Path, mask: Masker) -> None:
    # Element by element, so a secret that looks like markup never breaks the XML.
    tree = ElementTree.parse(path)
    for el in tree.iter():
        el.text = el.text and mask(el.text)
        el.tail = el.tail and mask(el.tail)
        for key, value in el.attrib.items():
            el.attrib[key] = mask(value)
    tmp = path.with_name(f".{path.name}.masking")
    tree.write(tmp, encoding="UTF-8", xml_declaration=True)
    os.replace(tmp, path)


def mask_output_dir(output_dir: str, values: list[str], python: str = sys.executable) -> None:
    """Mask the secrets in every text file of a finished run's output directory, then
    produce log.html and report.html again from the masked output.xml: log.html holds
    its data compressed, out of reach of a text replace. `python` is the interpreter
    whose Robot Framework wrote output.xml. Fails closed: a log or report that cannot
    be produced again is removed."""
    if not values:
        return
    mask = masker(values)
    out = Path(output_dir)
    xml = out / "output.xml"
    pages = [p for p in (out / "log.html", out / "report.html") if p.is_file()]
    for path in [p for p in out.rglob("*") if p.is_file()]:
        try:
            if path == xml:
                _mask_output_xml(path, mask)
            elif path not in pages:
                data = path.read_bytes()
                masked = mask_bytes(data, mask)
                if masked != data:
                    _replace(path, masked)
        except Exception:
            # ponytail: a file that cannot be masked (a container-owned directory) is
            # removed rather than left readable; reports read this directory as is.
            logger.warning("cannot mask %s; removing it", path, exc_info=True)
            path.unlink(missing_ok=True)
    # Split logs (`--splitlog`) hold the same compressed data; the log produced again
    # embeds it.
    for split in out.glob("log-*.js"):
        split.unlink()
    if not pages:
        return
    cmd = [python, "-m", "robot.rebot", "--outputdir", str(out), "--nostatusrc"]
    cmd += ["--log", "log.html" if out / "log.html" in pages else "NONE"]
    cmd += ["--report", "report.html" if out / "report.html" in pages else "NONE"]
    try:
        done = subprocess.run(
            [*cmd, str(xml)], capture_output=True, text=True, timeout=600, check=False
        )
        error = done.stderr if done.returncode else None
    except (OSError, subprocess.SubprocessError) as e:
        error = str(e)
    if error is not None or not xml.is_file():
        logger.warning("cannot produce log and report again: %s", error)
        for page in pages:
            page.unlink(missing_ok=True)
