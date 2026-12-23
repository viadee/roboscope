"""The desktop recorder's translator and its loop around the capture process."""

from __future__ import annotations

import subprocess
import sys
import threading
import time

import pytest

from src.recording import desktop_recorder_task as drt
from src.recording.desktop_recorder_task import translate_uia_event


def _el(**kwargs):
    kwargs.setdefault("control_type", "Button")
    return {
        "control_type": kwargs["control_type"],
        "automation_id": kwargs.get("automation_id"),
        "name": kwargs.get("name"),
        "class_name": kwargs.get("class_name"),
        "ancestors": [],
    }


class TestKeywords:
    @pytest.mark.parametrize(
        "payload,keyword,args",
        [
            (
                {"kind": "start", "program": ["a.exe", "-x"]},
                "Start Process",
                {"program": ["a.exe", "-x"]},
            ),
            ({"kind": "click"}, "Pointer Click", {}),
            ({"kind": "click", "button": "RIGHT"}, "Pointer Click", {"button": "RIGHT"}),
            ({"kind": "dblclick"}, "Pointer Multi Click", {}),
            (
                {"kind": "scroll", "direction": "UP", "ticks": 2},
                "Pointer Scroll",
                {"direction": "UP", "ticks": 2},
            ),
            ({"kind": "type", "text": "alice@corp"}, "Keyboard Type", {"text": "alice@corp"}),
            ({"kind": "type", "secret": True}, "Keyboard Type", {"text": "%{PASSWORD}"}),
        ],
    )
    def test_each_kind(self, payload, keyword, args) -> None:
        cmd = translate_uia_event({**payload, "element": _el(automation_id="user")}, 0)
        assert cmd is not None
        assert (cmd.keyword, cmd.args) == (keyword, args)
        assert cmd.selector_candidates[0].strategy == "automation_id"

    def test_nothing_typed_is_no_step(self) -> None:
        assert translate_uia_event({"kind": "type", "text": ""}, 0) is None

    @pytest.mark.parametrize("inside", ["Menu", "ComboBox"])
    def test_a_step_in_an_open_popup_does_not_raise_the_window(self, inside) -> None:
        """Raising it closes the menu or the list, and the element is gone."""
        el = {**_el(control_type="ListItem", name="x"), "ancestors": [{"control_type": inside}]}
        cmd = translate_uia_event({"kind": "click", "element": el}, 0)
        assert cmd is not None and cmd.args == {"activate": False}


class TestUnknownKind:
    def test_unknown_returns_none(self) -> None:
        assert translate_uia_event({"kind": "teleport"}, 0) is None

    def test_missing_kind_returns_none(self) -> None:
        assert translate_uia_event({}, 0) is None


class TestIndexPropagation:
    def test_index_passes_through(self) -> None:
        for i in (0, 5, 42):
            cmd = translate_uia_event({"kind": "click", "element": _el(automation_id="x")}, i)
            assert cmd is not None
            assert cmd.index == i


class TestCandidatesShape:
    def test_empty_element_still_yields_some_xpath(self) -> None:
        # The absolute-control-type xpath from D.3 is always present.
        cmd = translate_uia_event({"kind": "click", "element": _el()}, 0)
        assert cmd is not None
        assert any(c.strategy == "xpath" for c in cmd.selector_candidates)


CAPTURE = """
import sys, json
for step in [{"kind": "ready"}, {"kind": "click", "element": {"control_type": "Button", "name": "OK"}}]:
    print(json.dumps(step), flush=True)
"""


@pytest.fixture
def loop(monkeypatch: pytest.MonkeyPatch):
    """`_desktop_loop` with a small program in place of the Windows capture."""
    seen: dict = {"steps": [], "phases": [], "status": []}
    monkeypatch.setattr(drt, "_mark_status", lambda _id, status, *_a: seen["status"].append(status))
    monkeypatch.setattr(drt, "enqueue_command", lambda _id, cmd: seen["steps"].append(cmd.keyword))
    monkeypatch.setattr(drt, "enqueue_lifecycle", lambda _id, ev: seen["phases"].append(ev.phase))

    def start(code: str):
        real = subprocess.Popen
        monkeypatch.setattr(
            drt.subprocess, "Popen", lambda _argv, **kw: real([sys.executable, "-c", code], **kw)
        )
        return seen

    return start


class TestLoop:
    def test_steps_arrive_and_stop_ends_the_capture_at_once(self, loop) -> None:
        seen = loop(CAPTURE + "sys.stdin.read()")
        stop = threading.Event()
        thread = threading.Thread(target=drt._desktop_loop, args=(1, stop), daemon=True)
        thread.start()
        deadline = time.monotonic() + 20
        while not seen["steps"] and time.monotonic() < deadline:
            time.sleep(0.02)
        assert seen["phases"] == ["browser_starting", "browser_ready"]
        assert seen["steps"] == ["Pointer Click"]
        began = time.monotonic()
        stop.set()
        thread.join(timeout=5)
        assert not thread.is_alive()
        assert time.monotonic() - began < 2
        assert seen["status"] == ["completed"]

    def test_a_capture_that_fails_is_reported_with_its_reason(self, loop) -> None:
        loop("import sys; sys.exit('There is no desktop')")
        with pytest.raises(RuntimeError, match="There is no desktop"):
            drt._desktop_loop(1, threading.Event())
