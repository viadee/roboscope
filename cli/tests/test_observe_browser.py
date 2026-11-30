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


def roboscope(cwd, *args):
    env = {k: v for k, v in os.environ.items() if k != "ROBOSCOPE_ENGINE"}
    result = subprocess.run(
        ["roboscope", *args], check=False, capture_output=True, text=True, cwd=cwd, env=env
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
