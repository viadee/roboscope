"""A single-page app through the real recorder: nothing lost, nothing doubled, in order."""

from __future__ import annotations

import asyncio
import threading
from pathlib import Path

import pytest

from src.recording import v2_recorder_task as task
from tests.recording.test_v2_recorder_e2e import _http_server_for_dir

pytestmark = pytest.mark.integration


def test_steps_of_a_single_page_app(monkeypatch):
    pytest.importorskip("playwright")
    from playwright.async_api import async_playwright

    async def chromium() -> bool:
        try:
            async with async_playwright() as pw:
                await (await pw.chromium.launch()).close()
            return True
        except Exception:
            return False

    if not asyncio.run(chromium()):
        pytest.skip("playwright chromium not installed")

    commands = []
    monkeypatch.setattr(task, "enqueue_command", lambda _s, c: commands.append(c))

    async def actions(page):
        async def fill(testid: str, text: str) -> None:
            await page.click(f"[data-testid={testid}]")
            await page.keyboard.type(text)

        await fill("user", "ada")
        await fill("pin", "1234")
        await page.click("[data-testid=sign-in]")
        for item in ("Milk", "Bread", "Bread"):
            await fill("new-item", item)
            await page.keyboard.press("Enter")
        await fill("new-item", "Eggs")
        await page.click("[data-testid=add-bike]")
        await page.click("[data-testid=active]")
        await page.wait_for_timeout(300)

    url, stop = _http_server_for_dir(Path(__file__).parent.parent / "fixtures")
    try:
        asyncio.run(
            task._recorder_loop(
                1,
                f"{url}/recorder_app.html",
                threading.Event(),
                headless=True,
                test_actions=actions,
            )
        )
    finally:
        stop()

    steps = [
        (
            c.keyword,
            c.selector_candidates[0].value.split('"')[1] if c.selector_candidates else "",
            c.args.get("text") or c.args.get("key") or "",
        )
        for c in commands
    ]
    item = [("Click", "new-item", "")]
    enter = [("Press Keys", "new-item", "Enter")]
    assert steps == [
        ("Go To", "", ""),
        ("Click", "user", ""),
        ("Type Text", "user", "ada"),
        ("Click", "pin", ""),
        ("Type Text", "pin", "1234"),
        ("Click", "sign-in", ""),
        *item,
        ("Type Text", "new-item", "Milk"),
        *enter,
        *item,
        ("Type Text", "new-item", "Bread"),
        *enter,
        *item,
        ("Type Text", "new-item", "Bread"),
        *enter,
        *item,
        ("Type Text", "new-item", "Eggs"),
        ("Click", "add-bike", ""),
        ("Click", "active", ""),
    ]
