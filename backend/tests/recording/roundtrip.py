"""Record with the real recorder, write the test file, run it with the real libraries.

A recorder test that stops at the recorded commands does not notice a keyword that
Browser library lacks. So: `record` → `emit_robot` → `replay`.

The replay needs an environment with `robotframework-browser`:
`ROBOSCOPE_REPLAY_VENV`, or RoboScope's default environment on this computer. Without
it, or without Chromium, the tests are skipped, except in Gate 10 (see `conftest.py`).
"""

from __future__ import annotations

import asyncio
import functools
import os
import subprocess
import threading
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any
from unittest.mock import patch

import pytest

from src.recording import v2_recorder_task as task
from src.recording.robot_emit import emit_robot
from src.recording.selector_schema import RecordedFlow
from tests.recording.test_v2_recorder_e2e import _http_server_for_dir

FIXTURES = Path(__file__).parent.parent / "fixtures"


@functools.cache
def _has_chromium() -> bool:
    async def start() -> None:
        from playwright.async_api import async_playwright

        async with async_playwright() as pw:
            await (await pw.chromium.launch()).close()

    try:
        asyncio.run(start())
    except Exception:
        return False
    return True


@functools.cache
def replay_python() -> Path | None:
    """The Python of an environment that has Robot Framework and Browser library."""
    named = os.environ.get("ROBOSCOPE_REPLAY_VENV")
    venv = Path(named) if named else Path.home() / ".roboscope" / "venvs" / "roboscope-default"
    for python in (venv / "bin" / "python", venv / "Scripts" / "python.exe"):
        if python.exists():
            found = subprocess.run([python, "-c", "import robot, Browser"], capture_output=True)
            if found.returncode == 0:
                return python
    return None


def record(url: str, actions: Callable[[Any], Awaitable[None]]) -> RecordedFlow:
    """What the recorder makes of `actions`, done in its own browser at `url`."""
    if not _has_chromium():
        pytest.skip("Playwright's Chromium (playwright install chromium)")
    commands: list[Any] = []
    failed: list[BaseException] = []

    async def checked(page: Any) -> None:
        try:
            await actions(page)
            await page.wait_for_timeout(300)
        except BaseException as exc:  # the recorder only logs it
            failed.append(exc)
            raise

    # The tests use the menu by its labels, which a closed shadow root hides from them.
    menu = task.CONTEXT_MENU_SCRIPT.replace('mode: "closed"', 'mode: "open"')
    with (
        patch.object(task, "enqueue_command", lambda _session, command: commands.append(command)),
        patch.object(task, "CONTEXT_MENU_SCRIPT", menu),
    ):
        asyncio.run(
            task._recorder_loop(1, url, threading.Event(), headless=True, test_actions=checked)
        )
    if failed:
        raise failed[0]
    return RecordedFlow(session_id="1", transport="web_playwright", commands=commands)


async def choose(page: Any, selector: str, label: str, text: str | None = None) -> None:
    """An entry of the recorder's right-click menu; `text` replaces the suggestion."""
    await page.click(selector, button="right")
    await page.get_by_role("menuitem", name=label).click()
    if label.endswith("…"):
        if text is not None:
            await page.keyboard.type(text)
        await page.keyboard.press("Enter")


def steps(source: str) -> list[str]:
    """The steps after the start of the browser, without the recorder's ids."""
    body = source.split("wait_until=domcontentloaded\n", 1)[1]
    return [line.split("    # rbs:")[0].strip() for line in body.splitlines()]


def replay(source: str, directory: Path, **env: str) -> str:
    """Run the test file; its result file as text. Fails with the output if it did not pass."""
    python = replay_python()
    if python is None:
        pytest.skip("an environment with robotframework-browser (ROBOSCOPE_REPLAY_VENV)")
    file = directory / "recorded.robot"
    file.write_text(source, encoding="utf-8")
    done = subprocess.run(
        [python, "-m", "robot", "--variable", "HEADLESS:True", "--outputdir", directory, file],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
        env={**os.environ, "PYTHONIOENCODING": "utf-8", **env},
    )
    assert done.returncode == 0, f"{source}\n{done.stdout}\n{done.stderr}"
    return (directory / "output.xml").read_text(encoding="utf-8")


@pytest.fixture
def site():
    url, stop = _http_server_for_dir(FIXTURES)
    yield url
    stop()


__all__ = ["choose", "emit_robot", "record", "replay", "site", "steps"]
