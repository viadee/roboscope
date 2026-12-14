"""A run's secret values masked in its artifacts and its live output (#107).

Which secrets: the values of the run's environment variables marked secret, from
four characters on (as in the assistant's masking). Masking happens at rest, once,
when the run ends (`mask_output_dir`), before the report is parsed, so the
database only ever stores masked results; and on the way out (`run_masker` +
`mask_json`) for whatever was stored before, or before a variable became secret.

Every runner's output (subprocess, docker) goes through it in `execution.tasks`.

Not masked: the content of screenshots and other binary files (a secret shown in
an image stays in the image; file names are masked, `_mask_names`), and the
compressed data of a log.html stored before #107 until `mask_stored_runs` produces
it again.
"""

import html
import logging
import os
import shutil
import subprocess
import sys
from pathlib import Path
from xml.etree import ElementTree as ElementTreeWriter
from xml.sax.saxutils import escape

from defusedxml import ElementTree
from roboscope.masking import whole_values
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.assistant.masking import MIN_SECRET_CHARS, Masker, _decrypted, hosting_tokens

logger = logging.getLogger("roboscope.execution.masking")


def secret_values(db: Session, environment_id: int | None) -> list[str]:
    """Plaintext values of the environment's `is_secret` variables, and every
    repository's hosting token (#118), long enough to mask."""
    from src.environments.models import EnvironmentVariable
    from src.environments.service import decrypt_variable_value

    values = hosting_tokens(db)
    if environment_id is not None:
        rows = db.scalars(
            select(EnvironmentVariable).where(
                EnvironmentVariable.environment_id == environment_id,
                EnvironmentVariable.is_secret.is_(True),
            )
        )
        # A value that does not decrypt (SECRET_KEY changed) is skipped, as in the assistant.
        values += _decrypted(rows, decrypt_variable_value)
    return [v for v in values if v and len(v) >= MIN_SECRET_CHARS]


def secrets_masker(values: list[str]) -> Masker:
    """Masks the values as printed, JSON-escaped, and XML/HTML-escaped (a stored
    output.xml or log.html holds them escaped)."""
    forms = {f for v in values for f in (v, escape(v), escape(v, {'"': "&quot;"}), html.escape(v))}
    return whole_values(forms)


def run_masker(db: Session, environment_id: int | None) -> Masker:
    return secrets_masker(secret_values(db, environment_id))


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


def _masked_output_xml(data: bytes, mask: Masker) -> bytes:
    # Element by element, so a secret that looks like markup never breaks the XML.
    # An output.xml cut off mid-run does not parse: masked as text, as found.
    try:
        root = ElementTree.fromstring(data)
    except (ElementTree.ParseError, ValueError):
        return mask_bytes(data, mask)
    for el in root.iter():
        el.text = el.text and mask(el.text)
        el.tail = el.tail and mask(el.tail)
        for key, value in el.attrib.items():
            el.attrib[key] = mask(value)
    return ElementTreeWriter.tostring(root, encoding="UTF-8", xml_declaration=True)


def _mask_names(out: Path, mask: Masker) -> bool:
    """Rename every file and folder whose name holds a secret (a screenshot named after
    a value) to its masked name: the masked references in output.xml point to it again.
    A name that cannot be given (taken, or `*` on Windows) removes the file or folder.
    Whether a name held a secret."""
    changed = False
    for folder, dirs, files in os.walk(out, topdown=False):
        for name in dirs + files:
            masked = mask(name)
            if masked == name:
                continue
            changed = True
            path, target = Path(folder, name), Path(folder, masked)
            try:
                if target.exists():
                    raise FileExistsError(target)
                os.replace(path, target)
            except OSError:
                logger.warning("cannot rename %s; removing it", path, exc_info=True)
                try:
                    shutil.rmtree(path) if path.is_dir() else path.unlink()
                except OSError:
                    logger.error("cannot mask or remove %s", path)
    return changed


def mask_output_dir(output_dir: str, values: list[str], python: str = sys.executable) -> None:
    """Mask the secrets in every text file of a finished run's output directory, then
    produce log.html and report.html again from the masked output.xml: log.html holds
    its data compressed, out of reach of a text replace. `python` is the interpreter
    whose Robot Framework wrote output.xml. Fails closed: a log or report that cannot
    be produced again is removed. Output that held no secret is left as it is (log and
    report hold nothing output.xml does not)."""
    if not values:
        return
    mask = secrets_masker(values)
    out = Path(output_dir)
    changed = _mask_names(out, mask)
    xml = out / "output.xml"
    pages = [p for p in (out / "log.html", out / "report.html") if p.is_file()]
    for path in [p for p in out.rglob("*") if p.is_file()]:
        try:
            if path in pages:
                continue
            data = path.read_bytes()
            masked = (_masked_output_xml if path == xml else mask_bytes)(data, mask)
            if masked != data:
                changed = True
                _replace(path, masked)
        except Exception:
            # A file that cannot be rewritten is removed rather than left readable. In a
            # folder a container's root user made, neither works: it stays, and the report
            # endpoints mask it on the way out.
            logger.warning("cannot mask %s; removing it", path, exc_info=True)
            try:
                path.unlink(missing_ok=True)
            except OSError:
                logger.error("cannot mask or remove %s", path)
    # Split logs (`--splitlog`) hold the same compressed data; the log produced again
    # embeds it.
    if not changed:
        return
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


def mask_stored_runs(db: Session) -> int:
    """Mask the output of every finished run with its environment's secret values as
    they are now (output stored before #107, or before a variable became secret).
    Returns how many run directories were gone through."""
    from src.environments.models import Environment
    from src.environments.venv_utils import get_python_path
    from src.execution.models import ExecutionRun, RunnerType, RunStatus, RunType

    runs = db.scalars(
        select(ExecutionRun).where(
            ExecutionRun.output_dir.is_not(None),
            ExecutionRun.status.not_in([RunStatus.PENDING, RunStatus.RUNNING]),
        )
    ).all()
    done = 0
    for run in runs:
        if not Path(run.output_dir).is_dir():
            continue
        env = db.get(Environment, run.environment_id) if run.environment_id else None
        # As `execution.tasks` chose: the environment's Robot Framework for a subprocess
        # run, the server's for a docker run (ponytail: the venv as it is now, not as it
        # was at the run; a rebot that fails removes log and report, output.xml stays).
        docker = run.run_type != RunType.WORKSPACE and RunnerType.DOCKER in (
            run.runner_type,
            env and env.default_runner_type,
        )
        venv = env.venv_path if env and not docker else None
        python = get_python_path(venv) if venv and Path(venv).exists() else sys.executable
        mask_output_dir(run.output_dir, secret_values(db, run.environment_id), python)
        done += 1
    return done
