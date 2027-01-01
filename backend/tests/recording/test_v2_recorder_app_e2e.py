"""A single-page app through the real recorder: nothing lost, nothing doubled, in order."""

from __future__ import annotations

import pytest

from tests.recording.roundtrip import emit_robot, record, replay, site  # noqa: F401

pytestmark = pytest.mark.integration


def test_steps_of_a_single_page_app(site, tmp_path):  # noqa: F811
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

    flow = record(f"{site}/recorder_app.html", actions)

    steps = [
        (
            c.keyword,
            c.selector_candidates[0].value.split('"')[1] if c.selector_candidates else "",
            c.args.get("text") or c.args.get("key") or "",
        )
        for c in flow.commands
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
    replay(emit_robot(flow), tmp_path)
