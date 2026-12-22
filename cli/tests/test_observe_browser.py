"""One real observe through rf-mcp and Browser against a local fixture page.

Browser tier: needs robotframework-browser with `rfbrowser init chromium` in the
environment. Run with `pytest -m browser`; not part of Gate 9.
"""

import os
import subprocess
from pathlib import Path

import pytest

pytestmark = pytest.mark.browser

PAGE = (Path(__file__).resolve().parent / "site" / "orders.html").as_uri()
CARDS = (Path(__file__).resolve().parent / "site" / "cards.html").as_uri()


def roboscope(cwd, *args):
    # The guard rail needs a target map; the fixture pages are file URLs without a host.
    (cwd / "targets.toml").write_text('[site]\ntechnology = "web"\n')
    env = {k: v for k, v in os.environ.items() if k != "ROBOSCOPE_ENGINE"}
    result = subprocess.run(
        ["roboscope", *args], check=False, capture_output=True, encoding="utf-8", cwd=cwd, env=env
    )
    return result


def step(cwd, *args):
    result = roboscope(cwd, "step", "--session", "web", *args)
    assert result.returncode == 0, result.stdout + result.stderr
    return result.stdout


def test_observe_a_live_page_with_two_identically_labelled_buttons(tmp_path):
    try:
        roboscope(tmp_path, "session", "start", "web")
        step(tmp_path, "Import Library", "Browser")
        step(tmp_path, "New Browser", "chromium", "headless=True")
        step(tmp_path, "New Page", PAGE)

        result = roboscope(tmp_path, "observe", "--session", "web")

        assert result.returncode == 0, result.stderr
        lines = result.stdout.splitlines()
        assert lines[0] == f'page "Orders"  {PAGE}  209 elements, 10 distinct'
        assert lines[-1] == "full page: .roboscope/observe/web.json"
        saves = [line for line in lines if line.startswith('button "Save"  ')]
        assert len(saves) == 2
        assert saves[0].split("  ")[1] != saves[1].split("  ")[1]
        assert 'button "Open" x200  role=button[name="Open"] >> nth=<i>' in lines
        assert lines.count("textbox  no unique locator") == 2  # the two bare note inputs
        assert len(result.stdout) < 800

        # Independent check: every printed locator matches exactly one live element.
        for line in lines[1:-1]:
            locator = line.split("  ")[1]
            if locator == "no unique locator":
                continue
            locator = locator.replace(">> nth=<i>", ">> nth=7")
            assert step(tmp_path, "Get Element Count", locator) == "PASS  1\n", line
    finally:
        roboscope(tmp_path, "session", "close", "web")


def test_shadow_dom_elements_are_listed_and_their_locators_drive_the_page(tmp_path):
    try:
        roboscope(tmp_path, "session", "start", "web")
        step(tmp_path, "Import Library", "Browser")
        # channel=chromium: Playwright's default headless shell may never fire
        # requestAnimationFrame (seen on macOS), so Click waits forever for "stable".
        step(tmp_path, "New Browser", "chromium", "headless=True", "channel=chromium")
        step(tmp_path, "New Page", CARDS)

        result = roboscope(tmp_path, "observe", "--session", "web")

        assert result.returncode == 0, result.stderr
        lines = result.stdout.splitlines()
        assert lines[0] == f'page "Cards"  {CARDS}  7 elements, 7 distinct'
        notes = [line.split("  ")[1] for line in lines if line.startswith('textbox "Note"  ')]
        assert notes == [
            '#card-a >> role=textbox[name="Note"]',
            '#card-b >> role=textbox[name="Note"]',
        ]
        confirm_b = next(line for line in lines if line.startswith('button "Confirm"  #card-b'))

        # The printed locators work in a step: fill the field and press the button in card B.
        step(tmp_path, "Fill Text", notes[1], "rush")
        step(tmp_path, "Click", confirm_b.split("  ")[1])
        assert step(tmp_path, "Get Text", "#status") == "PASS  confirmed B-2\n"

        region = roboscope(tmp_path, "observe", "--session", "web", "#card-b")

        assert region.returncode == 0, region.stderr
        assert region.stdout.splitlines()[1:-1] == [
            'textbox "Note"  #card-b >> role=textbox[name="Note"]',
            '  input name="note"  value="rush"',
            'button "Confirm"  #card-b >> role=button[name="Confirm"]',
            '  button class="confirm"  also #card-b >> text="Confirm", #card-b button.confirm',
        ]
        assert region.stdout.splitlines()[-1] == "full region: .roboscope/observe/region/web.json"

        form = roboscope(tmp_path, "observe", "--session", "web", "#order-form").stdout
        assert '  input type="checkbox" name="express"  checked' in form
        assert '  button class="btn" type="submit"  disabled' in form

        one = roboscope(tmp_path, "observe", "--session", "web", '[data-testid="customer"]')
        assert one.stdout.splitlines()[1:3] == [
            'textbox "Customer"  [data-testid="customer"]',
            (
                '  input name="customer" data-testid="customer"  value="Acme" required'
                '  also role=textbox[name="Customer"]'
            ),
        ]

        missing = roboscope(tmp_path, "observe", "--session", "web", "#nope")
        assert (missing.returncode, missing.stderr) == (
            2,
            "error: region #nope matches no element on the page\n",
        )
    finally:
        roboscope(tmp_path, "session", "close", "web")
