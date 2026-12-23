"""The desktop recorder's capture, without Windows: keys, element lookup, steps."""

from __future__ import annotations

import sys
import time
from types import SimpleNamespace

import pytest

from src.recording.desktop_capture import Keys, Recorder, Search, answer, chooser, literal, show
from src.recording.desktop_recorder_task import translate_uia_event
from src.recording.robot_emit import emit_robot
from src.recording.selector_schema import RecordedFlow

LAYOUT = {0x41: ("a", "A", ""), 0x51: ("q", "Q", "@"), 0xE2: ("<", ">", "|"), 0xDD: (("dead", "´"),) * 3,
          0x45: ("e", "E", "€"), 0x20: (" ", " ", " "), 0xBB: ("+", "*", "~"), 0x53: ("s", "S", "")}  # fmt: skip


def keys(*events) -> list[str]:
    """`events`: a virtual key to press and release, or (key, down)."""
    k = Keys(lambda vk, scan, shift, altgr: LAYOUT.get(vk, ("",) * 3)[2 if altgr else int(shift)])
    out = []
    for ev in events:
        for vk, down in [ev] if isinstance(ev, tuple) else [(ev, True), (ev, False)]:
            out.append(k.feed(vk, 0, down))
    return [o for o in out if o]


SHIFT, CTRL, ALT, ALTGR = 0xA0, 0xA2, 0xA4, 0xA5


@pytest.mark.parametrize(
    "events,typed",
    [
        ([0x41, 0x20], ["a", " "]),
        ([(SHIFT, True), 0x41, (SHIFT, False), 0x41], ["A", "a"]),
        ([0xE2], [r"\<"]),
        ([0xDD, 0x45], ["é"]),
        ([0xDD, 0x20], ["´"]),
        # AltGr arrives as Ctrl and AltGr: a character, no shortcut.
        ([(CTRL, True), (ALTGR, True), 0x51, (ALTGR, False), (CTRL, False)], ["@"]),
        ([(CTRL, True), 0x53, (CTRL, False)], ["<Ctrl+S>"]),
        ([(CTRL, True), 0xBB, (CTRL, False)], ["<Ctrl+PLUS>"]),
        ([(ALT, True), 0x73, (ALT, False)], ["<Alt+F4>"]),
        ([(SHIFT, True), 0x09, (SHIFT, False), 0x0D], ["<Shift+Tab>", "<Return>"]),
    ],
)
def test_keys_become_platynui_sequences(events, typed):
    assert keys(*events) == typed


def test_a_character_sent_as_such_is_taken():
    assert Keys(lambda *a: "").feed(0xE7, ord("ß"), True) == "ß"
    assert literal(r"C:\<x>") == r"C:\\\<x\>"


# --- a small application -------------------------------------------------------------------


class Node:
    def __init__(self, role, name="", parent=None, box=(0, 0, 10, 10), ns="control", **attrs):
        self.role, self.name, self._parent, self.namespace = role, name, parent, ns
        self.runtime_id = f"{role}-{name}-{id(self)}"
        x, y, w, h = box
        self._attrs = {"Bounds": SimpleNamespace(x=x, y=y, width=w, height=h), **attrs}

    def attribute(self, name, namespace=None):
        return self._attrs[name]

    def ancestors(self):
        return [self._parent, *self._parent.ancestors()] if self._parent else []


APP = Node("Application", "shop", ns="app")
WINDOW = Node("Window", "Order 17", APP)
OK = Node("Button", "OK", WINDOW, (0, 0, 10, 10), Id="ok")
LABEL = Node("Text", "OK", OK, (0, 0, 10, 10))
FIELD = Node("Edit", "Name", WINDOW, (20, 0, 10, 10), Id="name", IsFocused=True)
SECRET = Node("Edit", "Password", WINDOW, (40, 0, 10, 10), Id="pw", IsFocused=True, IsPassword=True)
MENU = Node("MenuItem", "File", Node("MenuBar", "", WINDOW), (60, 0, 10, 10))
SAVE = Node("MenuItem", 'Save "all"', Node("Menu", "File", APP), (60, 20, 10, 10))
CANVAS = Node("Pane", "", WINDOW, (100, 100, 200, 200))
PLACES = {
    (5, 5): LABEL,
    (25, 5): FIELD,
    (45, 5): SECRET,
    (65, 5): MENU,
    (65, 25): SAVE,
    (150, 160): CANVAS,
}


class Runtime:
    found: list = []
    focused = None

    def element_at_point(self, x, y):
        return PLACES.get((x, y))

    def evaluate(self, xpath):
        return self.found

    def evaluate_single(self, xpath):
        return self.focused

    def clear_cache(self):
        pass


@pytest.fixture
def desk():
    now = [0.0]
    steps: list[dict] = []
    runtime = Runtime()
    rec = Recorder(
        runtime,
        steps.append,
        lambda ev: ev["pid"] == 7,
        lambda request, _seconds: list(answer(runtime, request)),
        lambda: now[0],
    )

    def wait(seconds):
        now[0] += seconds
        rec.tick()

    def click(x, y, button="LEFT", pid=7):
        rec.feed({"kind": "down", "x": x, "y": y, "button": button, "pid": pid})

    def typed(*sequence, pid=7):
        for k in sequence:
            rec.feed({"kind": "key", "keys": k, "pid": pid})

    return SimpleNamespace(
        rec=rec, steps=steps, wait=wait, click=click, typed=typed, runtime=runtime
    )


def kinds(desk) -> list[tuple]:
    return [(s["kind"], (s.get("element") or {}).get("name"), s.get("text")) for s in desk.steps]


def test_a_click_on_a_label_is_a_click_on_its_button(desk):
    desk.click(5, 5)
    assert desk.steps == []  # it could become a double click
    desk.wait(0.6)
    assert kinds(desk) == [("click", "OK", None)]
    assert desk.steps[0]["element"]["control_type"] == "Button"


def test_a_double_click_is_one_step_and_a_right_click_keeps_its_button(desk):
    desk.click(5, 5)
    desk.wait(0.2)
    desk.click(6, 5)
    desk.click(25, 5, "RIGHT")
    desk.wait(1)
    assert [(s["kind"], s.get("button")) for s in desk.steps] == [
        ("dblclick", None),
        ("click", "RIGHT"),
    ]


def test_text_is_one_step_with_corrections_applied_and_ends_with_a_key(desk):
    desk.click(25, 5)
    desk.runtime.focused = FIELD
    desk.typed("A", "x", "<Backspace>", "b", "<Return>", "c")
    desk.wait(1.1)
    assert kinds(desk)[1:] == [("type", "Name", "Ab<Return>"), ("type", "Name", "c")]


def test_a_password_is_never_recorded(desk):
    desk.click(45, 5)
    desk.typed("h", "u", "n", "t", "<Return>")
    desk.wait(2)
    assert "hunt" not in repr(desk.steps)
    assert [(s.get("secret"), s.get("text")) for s in desk.steps[1:]] == [
        (True, None),
        (None, "<Return>"),
    ]


def test_the_focus_is_searched_when_no_click_tells_it(desk):
    desk.runtime.focused = FIELD
    desk.typed("a")
    desk.wait(2)
    desk.runtime.focused = SECRET
    desk.typed("b")
    desk.wait(2)
    assert [(s["element"]["name"], s.get("text"), s.get("secret")) for s in desk.steps] == [
        ("Name", "a", None),
        ("Password", None, True),
    ]


def test_text_that_goes_to_an_unknown_place_could_be_a_password(desk):
    desk.typed("h", "i", "<Ctrl+S>")
    desk.typed("<Return>")
    desk.wait(2)
    assert [(s.get("secret"), s.get("text")) for s in desk.steps] == [
        (True, None),
        (None, "<Ctrl+S>"),
        (None, "<Return>"),
    ]


SEARCH = """
import json, sys, time
for line in sys.stdin:
    request = json.loads(line)
    print(json.dumps({"selector": "a", "ids": ["1"]}), flush=True)
    if request.get("slow"):
        time.sleep(60)
    print("{}", flush=True)
"""


def test_a_search_that_hangs_is_ended_and_the_next_one_works():
    """An open drop-down list blocks PlatynUI for half a minute."""
    search = Search([sys.executable, "-c", SEARCH])
    found = [{"selector": "a", "ids": ["1"]}]
    assert search.ask({}, 20) == found
    hanging = search._process
    began = time.monotonic()
    assert search.ask({"slow": True}, 1) == found
    assert time.monotonic() - began < 5
    hanging.wait(timeout=10)
    assert search.ask({}, 20) == found
    search._process.kill()


def test_other_programs_are_not_recorded_but_end_what_was_typed(desk):
    desk.click(25, 5)
    desk.typed("a")
    desk.typed("secret", pid=9)
    desk.click(5, 5, pid=9)  # Stop, in the browser
    assert kinds(desk) == [("click", "Name", None), ("type", "Name", "a")]


def test_an_element_seen_under_the_resting_mouse_survives_its_own_click(desk, monkeypatch):
    desk.rec.feed({"kind": "move", "x": 65, "y": 25, "pid": 7})
    monkeypatch.delitem(PLACES, (65, 25))  # the menu closes
    desk.wait(0.3)
    desk.click(65, 25)
    desk.wait(1)
    assert kinds(desk) == [("click", 'Save "all"', None)]


def test_wheel_turns_are_one_step(desk):
    for _ in range(3):
        desk.rec.feed({"kind": "wheel", "x": 150, "y": 160, "delta": -120, "pid": 7})
    desk.wait(1)
    assert [(s["kind"], s["direction"], s["ticks"]) for s in desk.steps] == [("scroll", "DOWN", 3)]


def test_the_selectors_are_checked_in_the_application(desk):
    twin = Node("Button", "OK", WINDOW)
    desk.runtime.found = [twin, OK]
    desk.click(5, 5)
    desk.wait(1)
    first = translate_uia_event(desk.steps[0], 0).selector_candidates[0]
    assert (
        not first.verified_unique and first.value.startswith("(") and first.value.endswith(")[2]")
    )
    desk.runtime.found = [OK]
    desk.click(5, 5)
    desk.wait(1)
    first = translate_uia_event(desk.steps[1], 0).selector_candidates[0]
    assert first.verified_unique
    assert first.value == '/app:Application[@Name="shop"]//Button[@Id="ok"]'


def test_the_whole_way_from_the_input_to_the_test(desk):
    steps = desk.steps
    steps.append({"kind": "start", "program": [r"C:\Program Files\shop.exe", "--demo"]})
    desk.click(65, 5)
    desk.click(65, 25)
    desk.click(45, 5)
    desk.typed("p")
    desk.click(150, 160)
    desk.wait(1)
    desk.click(25, 5)
    desk.typed("a=b", "  ", "${x}", literal("<"))
    desk.wait(2)
    commands = [translate_uia_event(s, i) for i, s in enumerate(steps)]
    for c in commands:
        c.id = ""
    text = emit_robot(RecordedFlow(transport="desktop_windows", session_id="3", commands=commands))
    shop = '/app:Application[@Name="shop"]'
    assert text.splitlines() == [
        "*** Settings ***",
        "Library           PlatynUI.BareMetal",
        "Library           Process",
        "",
        "*** Test Cases ***",
        "Recording 3",
        "    [Teardown]    Terminate All Processes    kill=True",
        r"    Start Process    C:\\Program Files\\shop.exe    --demo",
        f"    Activate Window    ({shop}/Window)[1]",
        f'    Pointer Click    {shop}//MenuItem[@Name="File"]    activate=False',
        f'    Pointer Click    {shop}//MenuItem[@Name="Save ""all"""]    activate=False',
        f'    Pointer Click    {shop}//Edit[@Id="pw"]',
        f'    Keyboard Type    {shop}//Edit[@Id="pw"]    %{{PASSWORD}}',
        f"    Pointer Click    {shop}/Window/Pane    x=50    y=60",
        f'    Pointer Click    {shop}//Edit[@Id="name"]',
        f'    Keyboard Type    {shop}//Edit[@Id="name"]    a\\=b ${{SPACE}}\\${{x}}\\\\<',
    ]


def test_which_programs_belong_to_the_recording():
    info = {1: ("chrome.exe", 5.0), 2: ("shop.exe", 5.0), 3: ("helper.exe", 101.0),
            4: ("word.exe", 5.0), 5: ("applicationframehost.exe", 5.0)}  # fmt: skip
    one = chooser([r"C:\x\Shop.exe"], own=1, since=100.0, info=lambda p: info[p])
    assert [p for p in info if one({"pid": p})] == [2, 3, 5]
    every = chooser(None, own=1, since=100.0, info=lambda p: info[p])
    assert [p for p in info if every({"pid": p})] == [2, 3, 4, 5]
    assert not every({"pid": 4, "cls": "Shell_TrayWnd"})


def test_the_started_program_comes_to_the_front():
    now = [0.0]
    old = Node("Application", "old", ns="app", ProcessId=1)
    new = Node("Application", "new", ns="app", ProcessId=2)
    raised = []
    runtime = SimpleNamespace(
        clear_cache=lambda: None,
        evaluate=lambda _x: [old, new] if now[0] > 1 else [old],
        evaluate_single=lambda x: x if "=2]/Window" in x and now[0] > 2 else None,
        bring_to_front=raised.append,
    )

    def run():
        return show(
            runtime,
            100.0,
            lambda pid: ("x.exe", {1: 5.0, 2: 100.4}[pid]),
            clock=lambda: now[0],
            sleep=lambda s: now.__setitem__(0, now[0] + s),
        )

    assert run() and raised == ["/app:Application[@ProcessId=2]/Window"]
    new._attrs["ProcessId"] = 1  # it handed over to the one that already runs
    assert not run() and raised == ["/app:Application[@ProcessId=2]/Window"]


def test_the_library_that_replays_fits_the_one_that_records():
    """Unpinned, pip installs PlatynUI's old 0.9 without these keywords."""
    from pathlib import Path

    from src.environments.tasks import pinned
    from src.explorer.library_mapping import resolve_pypi_package

    requirement = pinned(resolve_pypi_package("PlatynUI.BareMetal") or "")
    assert requirement.startswith("robotframework-platynui==")
    version = requirement.split("==")[1]
    pyproject = (Path(__file__).parents[2] / "pyproject.toml").read_text(encoding="utf-8")
    assert f'"platynui-native=={version};' in pyproject
    assert pinned("robotframework-requests") == "robotframework-requests"
