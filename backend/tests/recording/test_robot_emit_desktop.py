"""Desktop recordings as a test for PlatynUI.BareMetal.

The whole way from the input to the text is in `test_desktop_capture.py`."""

from __future__ import annotations

import pytest

from src.recording.robot_emit import emit_robot
from src.recording.selector_schema import RecordedCommand, RecordedFlow, SelectorCandidate

EDIT = '/app:Application[@Name="shop"]//Edit[@Id="user"]'


def _flow(*commands: RecordedCommand, transport: str = "desktop_windows") -> RecordedFlow:
    return RecordedFlow(transport=transport, session_id="1", name="Flow", commands=list(commands))


def _cmd(keyword: str, value: str | None = EDIT, **kwargs) -> RecordedCommand:
    found = (
        [SelectorCandidate(strategy="automation_id", value=value, quality_score=92)]
        if value
        else []
    )
    kwargs = {"index": 0, "id": "deskcmd00001", **kwargs}
    return RecordedCommand(keyword=keyword, selector_candidates=found, **kwargs)


def _step(cmd: RecordedCommand) -> str:
    return emit_robot(_flow(cmd)).splitlines()[-1]


@pytest.mark.parametrize("transport", ["desktop_windows", "desktop_macos"])
def test_desktop_flows_use_platynui(transport):
    out = emit_robot(_flow(transport=transport))
    assert "Library           PlatynUI.BareMetal" in out
    assert "Browser" not in out and "HEADLESS" not in out


@pytest.mark.parametrize("transport", ["web_playwright", "chrome_extension"])
def test_web_flows_keep_the_browser_library(transport):
    assert "Library           Browser" in emit_robot(_flow(transport=transport))


def test_the_selector_is_written_as_it_is_with_the_step_id():
    """`# rbs:<id>` links the step to its candidates in the sidecar, as for web."""
    assert _step(_cmd("Pointer Click")) == f"    Pointer Click    {EDIT}    # rbs:deskcmd00001"


def test_arguments_follow_the_selector():
    cmd = _cmd("Pointer Scroll", args={"direction": "DOWN", "ticks": 3}, id="")
    assert _step(cmd) == f"    Pointer Scroll    {EDIT}    direction=DOWN    ticks=3"


@pytest.mark.parametrize(
    "typed,cell",
    [
        ("alice@corp", "alice@corp"),
        ("a=b", r"a\=b"),
        ("#1", r"\#1"),
        ("  x ", "${SPACE}${SPACE}x${SPACE}"),
        (r"C:\x", r"C:\\x"),
        ("%{HOME}", "%{HOME}"),
        ("${x}", r"\${x}"),
        (" ", "${SPACE}"),
    ],
)
def test_typed_text_arrives_as_it_was_typed(typed, cell):
    assert _step(_cmd("Keyboard Type", args={"text": typed}, id="")).split(EDIT)[1] == f"    {cell}"


def test_typing_without_an_element_goes_to_the_focus():
    cmd = _cmd("Keyboard Type", None, args={"text": "<Return>"}, id="")
    assert _step(cmd) == "    Keyboard Type    ${None}    <Return>"


def test_a_click_without_an_element_is_a_comment_and_a_warning(caplog):
    """A call without its element would click wherever the mouse happens to be."""
    caplog.set_level("WARNING", logger="roboscope.recording.emit")
    step = _step(_cmd("Pointer Click", None))
    assert step.strip().startswith("# RBSCOPE: dropped Pointer Click")
    assert "cmd.id=deskcmd00001" in step
    (warning,) = [r.getMessage() for r in caplog.records]
    assert "Pointer Click" in warning and "deskcmd00001" in warning and "desktop" in warning
