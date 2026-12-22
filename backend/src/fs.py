"""File-system helpers that behave the same on Windows and POSIX."""

import logging
import os
import shutil
import stat
import sys
from pathlib import Path

logger = logging.getLogger("roboscope.fs")


def remove_tree(path: str | Path, ignore_errors: bool = False) -> None:
    """``shutil.rmtree`` that also removes read-only files.

    Git writes its pack files read-only. POSIX removes them anyway; Windows
    refuses (WinError 5), which left a deleted clone's ``.git`` behind and made
    the next clone into the same folder fail.
    """

    def retry(func, name, _exc) -> None:
        os.chmod(name, stat.S_IWRITE)
        func(name)

    if ignore_errors and not Path(path).exists():
        return
    try:
        if sys.platform != "win32":
            shutil.rmtree(path)
        elif sys.version_info >= (3, 12):  # noqa: UP036 - 3.11 is supported too
            shutil.rmtree(path, onexc=retry)
        else:
            shutil.rmtree(path, onerror=retry)
    except OSError:
        if not ignore_errors:
            raise
        logger.warning("could not remove %s completely", path, exc_info=True)
        shutil.rmtree(path, ignore_errors=True)  # what can go, goes
