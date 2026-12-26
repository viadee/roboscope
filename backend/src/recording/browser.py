"""The browser the recorder opens.

The distributions ship no Chromium, so Playwright's own download is usually missing.
Then the recorder takes the Chromium of a test environment (the browser the recorded
test will run in), and after that an installed Chrome or Edge.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

from src.config import settings

NO_BROWSER = (
    "No browser found for the recorder. Set up an environment with the Browser library "
    "(Environments), or install Chrome or Edge on the computer RoboScope runs on."
)
_IN_VENV = "site-packages/Browser/wrapper/node_modules/playwright-core/.local-browsers/chromium-*"
_PROGRAMS = ("chrome-win*/chrome.exe", "chrome-linux*/chrome", "chrome-mac*/*.app/Contents/MacOS/*")


def _missing(exc: Exception) -> bool:
    text = str(exc)
    return "Executable doesn't exist" in text or "is not found at" in text


def _fallbacks() -> Iterator[dict[str, Any]]:
    """Launch options to try when Playwright's own Chromium is missing, best first."""
    venvs = Path(settings.VENVS_DIR)
    found = [
        program
        for lib in ("Lib", "lib/python*")
        for build in venvs.glob(f"*/{lib}/{_IN_VENV}")
        for pattern in _PROGRAMS
        for program in build.glob(pattern)
        if program.is_file()
    ]
    for program in sorted(found, key=lambda p: p.stat().st_mtime, reverse=True):
        yield {"executable_path": str(program)}
    yield {"channel": "chrome"}
    yield {"channel": "msedge"}


async def launch_async(chromium: Any, **options: Any) -> Any:
    try:
        return await chromium.launch(**options)
    except Exception as exc:
        if not _missing(exc):
            raise
    for extra in _fallbacks():
        try:
            return await chromium.launch(**options, **extra)
        except Exception as exc:
            if not _missing(exc):
                raise
    raise RuntimeError(NO_BROWSER)


def launch_sync(chromium: Any, **options: Any) -> Any:
    try:
        return chromium.launch(**options)
    except Exception as exc:
        if not _missing(exc):
            raise
    for extra in _fallbacks():
        try:
            return chromium.launch(**options, **extra)
        except Exception as exc:
            if not _missing(exc):
                raise
    raise RuntimeError(NO_BROWSER)
