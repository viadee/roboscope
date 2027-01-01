"""Passwords, the right-click menu and double clicks: recorded, written, replayed."""

from __future__ import annotations

import pytest

from src.recording.context_menu_script import ACTIONS
from tests.recording.roundtrip import (  # noqa: F401 (site is a fixture)
    choose,
    emit_robot,
    record,
    replay,
    site,
    steps,
)

pytestmark = pytest.mark.integration

LONG = "A note much longer than the sixty characters a label may have,  with ${odd} parts \\ #1."


def at(testid: str) -> str:
    return f'[data-testid="{testid}"]'


async def fill(page, testid: str, text: str) -> None:
    await page.click(at(testid))
    await page.keyboard.type(text)


def test_a_password_is_never_recorded_and_the_test_logs_in(site, tmp_path):  # noqa: F811
    async def actions(page):
        await fill(page, "user", "ada")
        await fill(page, "pass", "s3cr")
        await page.click(at("show"))  # it is a text field from here on
        await fill(page, "pass", "et")
        await page.keyboard.press("Enter")
        await page.click(at("login"))
        await choose(page, at("pass"), "Element is visible")
        await choose(page, at("hello"), "Text is …")

    flow = record(f"{site}/recorder_checks.html", actions)
    source = emit_robot(flow)

    assert "s3cr" not in flow.model_dump_json()
    secret = f"Type Secret    {at('pass')}    %PASSWORD"
    assert steps(source) == [
        f"Click    {at('user')}",
        f"Type Text    {at('user')}    ada",
        f"Click    {at('pass')}",
        secret,
        f"Click    {at('show')}",
        f"Click    {at('pass')}",
        secret,
        f"Press Keys    {at('pass')}    Enter",
        f"Click    {at('login')}",
        f"Wait For Elements State    {at('pass')}    visible",
        f"Get Text    {at('hello')}    ==    Welcome ada",
    ]
    assert "s3cret" not in replay(source, tmp_path, PASSWORD="s3cret")


def test_every_entry_of_the_menu_gives_a_step_that_runs(site, tmp_path):  # noqa: F811
    """A new entry of the menu needs its line here."""
    entries = [
        ("text_is", "#total", None),
        ("text_contains", "#total", "x"),
        ("visible", "#total", None),
        ("checked", at("terms"), None),
        ("unchecked", at("news"), None),
        ("gone", at("spinner"), None),
        ("loaded", "#total", None),
        ("hover", at("hint"), None),
        ("scroll", at("hint"), None),
        ("keys", at("search"), "Escape"),
        ("screenshot", "#total", None),
    ]
    assert {entry for entry, *_ in entries} == set(ACTIONS)
    titles = []

    async def actions(page):
        for entry, selector, text in entries:
            if entry == "gone":
                await page.click(at("load"))
            await choose(page, selector, ACTIONS[entry]["label"], text)
        titles.append(await page.title())

    source = emit_robot(record(f"{site}/recorder_checks.html", actions))

    assert steps(source) == [
        "Get Text    \\#total    ==    Total: \\${12} = 12 \\\\ 4 #1, tax included",
        "Get Text    \\#total    *=    x",
        "Wait For Elements State    \\#total    visible",
        f"Get Checkbox State    {at('terms')}    ==    checked",
        f"Get Checkbox State    {at('news')}    ==    unchecked",
        f"Click    {at('load')}",
        f"Wait For Elements State    {at('spinner')}    hidden",
        "Wait For Load State    networkidle",
        f"Hover    {at('hint')}",
        f"Scroll To Element    {at('hint')}",
        f"Press Keys    {at('search')}    Escape",
        "Take Screenshot    selector=\\#total",
    ]
    assert titles == ["Recorder checks fixture"]
    replay(source, tmp_path)


def test_double_click_and_odd_text(site, tmp_path):  # noqa: F811
    async def actions(page):
        await page.dblclick(at("counter"))
        await choose(page, at("counter"), "Text is …")
        await fill(page, "note", LONG)
        await choose(page, at("note"), "Text is …")

    source = emit_robot(record(f"{site}/recorder_checks.html", actions))

    assert steps(source)[:2] == [
        f"Click With Options    {at('counter')}    clickCount=2",
        f"Get Text    {at('counter')}    ==    opened",
    ]
    replay(source, tmp_path)


def test_a_wrong_password_fails_the_replayed_test(site, tmp_path):  # noqa: F811
    """The replay really checks something: without it every test above could pass empty."""

    async def actions(page):
        await fill(page, "user", "ada")
        await fill(page, "pass", "s3cret")
        await page.click(at("login"))
        await choose(page, at("hello"), "Text is …")

    source = emit_robot(record(f"{site}/recorder_checks.html", actions))
    with pytest.raises(AssertionError, match="Welcome ada"):
        replay(source, tmp_path, PASSWORD="another")
