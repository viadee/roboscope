"""Desktop capture: what the user does in a Windows application, as JSON lines.

Runs in processes of its own, never in the server (`desktop_recorder_task` starts it):

- The *hook* process owns the low-level mouse and keyboard hooks. Windows drops a hook
  whose callback is slow, so the callback only queues; nothing here asks UI Automation.
- The *recorder* process (`main`) starts the hook process, looks elements up with PlatynUI
  (`platynui_native`) and prints one event per line for `translate_uia_event`.
- The *search* process walks the application's tree (`answer`). An open drop-down list can
  block that for half a minute, and PlatynUI blocks the whole of Python meanwhile, so
  `Search` ends the process when it takes too long.

What the user types into a password field is not recorded, only that something was typed;
the same holds when it is not known what the text goes to.
Input that belongs to RoboScope's own browser window, the task bar or the desktop is
dropped; with a `program` given, so is the input of every program that was already running.
All of them end when their standard input closes, so none outlives the server.

`Recorder` and `Keys` know no Windows call and are tested with fakes on every system.
Not captured: drags, and input to programs that run as administrator (Windows keeps it
from a normal process).
"""

from __future__ import annotations

import json
import queue
import re
import subprocess
import sys
import threading
import time
import unicodedata
from collections.abc import Callable, Iterator
from dataclasses import asdict
from typing import Any

from src.recording.desktop_selector_synthesis import (
    DesktopAncestor,
    DesktopElementSnapshot,
    synthesise_desktop_selectors,
)

IDLE = 1.0  # seconds without a key after which typed text is one step
DOUBLE = 0.5  # seconds a click waits for the second one of a double click
NEAR = 4  # pixels within which two clicks are one place
HOVER_AGE = 2.0  # seconds an element looked up under the resting mouse stays valid
CHECKED = 4  # selectors checked against the running application
SHOW_SECONDS = 15  # how long a started program may take to open its window
CHECK_SECONDS = 1.5  # and the time for it: a large tree must not delay the recording
FOCUS_SECONDS = 3.0  # the time to find what has the keyboard
_SHELL = {"Shell_TrayWnd", "Shell_SecondaryTrayWnd", "Progman", "WorkerW"}
# A click lands on the label or icon inside the control that is meant.
_PARTS = {"Text", "Image"}
_WHOLES = {
    "Button",
    "CheckBox",
    "RadioButton",
    "Hyperlink",
    "MenuItem",
    "ListItem",
    "TreeItem",
    "TabItem",
    "DataItem",
    "HeaderItem",
    "SplitButton",
}
# Areas without parts of their own for UI Automation: there the place matters.
_AREAS = {"Pane", "Custom", "Window"}


# --- keys -----------------------------------------------------------------------------------

_NAMED = {
    0x08: "Backspace", 0x09: "Tab", 0x0D: "Return", 0x1B: "Escape", 0x21: "PageUp",
    0x22: "PageDown", 0x23: "End", 0x24: "Home", 0x25: "Left", 0x26: "Up", 0x27: "Right",
    0x28: "Down", 0x2D: "Insert", 0x2E: "Delete",
    **{0x70 + i: f"F{i + 1}" for i in range(24)},
}  # fmt: skip
_MODIFIERS = {
    0x10: "Shift", 0xA0: "Shift", 0xA1: "Shift", 0x11: "Ctrl", 0xA2: "Ctrl", 0xA3: "Ctrl",
    0x12: "Alt", 0xA4: "Alt", 0xA5: "AltGr", 0x5B: "Win", 0x5C: "Win",
}  # fmt: skip
_IGNORED = {0x14, 0x90, 0x91}  # lock keys: their effect is in the characters
_IN_SHORTCUT = {"+": "PLUS", "-": "MINUS", "<": "LESS", ">": "GREATER", " ": "Space"}
_DEAD = {"´": "\u0301", "`": "\u0300", "^": "\u0302", "¨": "\u0308", "~": "\u0303"}
_PACKET = 0xE7  # a character sent as such, by a program that types


class Keys:
    """Key events to PlatynUI's keyboard sequences: `a`, `\\<`, `<Return>`, `<Ctrl+S>`.

    `char(vk, scan, shift, altgr)` is the keyboard layout: the character, `("dead", c)`
    for an accent that waits for its letter, or ""."""

    def __init__(self, char: Callable[[int, int, bool, bool], str | tuple[str, str]]) -> None:
        self._char = char
        self._down: set[int] = set()
        self._dead = ""

    def feed(self, vk: int, scan: int, down: bool) -> str:
        if vk in _MODIFIERS:
            (self._down.add if down else self._down.discard)(vk)
            return ""
        if not down or vk in _IGNORED:
            return ""
        if vk == _PACKET:
            return literal(chr(scan))
        held = {_MODIFIERS[v] for v in self._down}
        altgr = "AltGr" in held or {"Ctrl", "Alt"} <= held
        shift = "Shift" in held
        shortcut = "Win" in held or (not altgr and bool(held & {"Ctrl", "Alt"}))
        if not shortcut and vk not in _NAMED:
            typed = self._char(vk, scan, shift, altgr)
            if isinstance(typed, tuple):
                self._dead = typed[1]
                return ""
            if typed and typed.isprintable():
                return literal(self._compose(typed))
            if not altgr:
                return ""
        self._dead = ""
        name = _NAMED.get(vk) or self._char(vk, scan, False, False)
        if not isinstance(name, str) or not name:
            return ""
        if vk not in _NAMED:
            name = _IN_SHORTCUT.get(name, name.upper())
        order = [m for m in ("Ctrl", "Alt", "Win", "Shift") if m in held]
        return f"<{'+'.join([*order, name])}>"

    def _compose(self, typed: str) -> str:
        dead, self._dead = self._dead, ""
        if not dead:
            return typed
        if typed == " ":
            return dead
        whole = unicodedata.normalize("NFC", typed + _DEAD.get(dead, ""))
        return whole if len(whole) == 1 else dead + typed


def literal(text: str) -> str:
    """Characters PlatynUI's keyboard sequences would read as syntax, escaped."""
    return re.sub(r"([\\<>])", r"\\\1", text)


# --- the recorder ---------------------------------------------------------------------------


def _get(node: Any, name: str, namespace: str | None = None) -> Any:
    try:
        return node.attribute(name, namespace) if namespace else node.attribute(name)
    except Exception:  # not every element has every attribute; a closed one has none
        return None


def _namespace(node: Any) -> str:
    ns = node.namespace
    return str(getattr(ns, "value", ns))


def _whole(node: Any) -> Any:
    if node.role in _PARTS:
        for parent in node.ancestors()[:2]:
            if parent.role in _WHOLES:
                return parent
    return node


def snapshot(node: Any) -> DesktopElementSnapshot:
    chain = node.ancestors()  # the nearest first
    app = next((a.name for a in chain if _namespace(a) == "app"), None)
    return DesktopElementSnapshot(
        control_type=node.role,
        namespace=_namespace(node),
        automation_id=_get(node, "Id"),
        name=node.name or None,
        class_name=_get(node, "ClassName", "native"),
        application=app,
        ancestors=[
            DesktopAncestor(
                control_type=a.role,
                namespace=_namespace(a),
                automation_id=_get(a, "Id"),
                name=a.name or None,
            )
            for a in reversed(chain)
            if _namespace(a) != "app" and a.role != "Desktop"
        ],
    )


class Recorder:
    """Input events to recorded steps. `emit` gets each finished step."""

    def __init__(
        self,
        runtime: Any,
        emit: Callable[[dict[str, Any]], None],
        wanted: Callable[[dict[str, Any]], bool],
        ask: Callable[[dict[str, Any], float], list[dict[str, Any]]],
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._runtime, self._emit, self._wanted, self._clock = runtime, emit, wanted, clock
        self._ask = ask  # `Search.ask`: the answers that came in time
        self._hover: tuple[float, int, int, Any, dict[str, Any] | None] | None = None
        self._click: tuple[float, dict[str, Any], dict[str, Any]] | None = None
        self._typed: list[str] = []
        self._typed_at = 0.0
        self._typed_in: dict[str, Any] | None = None
        self._secret = False
        self._scroll: dict[str, Any] | None = None
        self._scroll_at = 0.0
        self._last: Any = None  # the element clicked last: the first guess for the focus

    # -- events --

    def feed(self, ev: dict[str, Any]) -> None:
        kind = ev["kind"]
        if kind == "move":
            if self._wanted(ev):
                self._look(ev)
        elif kind == "down":
            self._down(ev)
        elif kind == "wheel":
            self._wheel(ev)
        elif kind == "key" and self._wanted(ev):
            self._key(ev)

    def tick(self) -> None:
        now = self._clock()
        if self._click and now - self._click[0] > DOUBLE:
            self._flush_click()
        if self._typed and now - self._typed_at > IDLE:
            self._flush_typed()
        if self._scroll and now - self._scroll_at > DOUBLE:
            self._flush_scroll()

    def flush(self) -> None:
        self._flush_click()
        self._flush_typed()
        self._flush_scroll()

    # -- mouse --

    def _look(self, ev: dict[str, Any]) -> None:
        """Look the element up while the mouse rests on it: a menu entry or the button that
        closes a dialog is gone by the time its click is worked on."""
        node = self._at(ev)
        self._hover = node and (self._clock(), ev["x"], ev["y"], node, self._element(node, ev))

    def _at(self, ev: dict[str, Any]) -> Any:
        try:
            node = self._runtime.element_at_point(float(ev["x"]), float(ev["y"]))
            return _whole(node) if node else None
        except Exception:
            return None

    def _down(self, ev: dict[str, Any]) -> None:
        if not self._wanted(ev):
            self.flush()  # e.g. on the way to "Stop": what was done so far is complete
            return
        before = self._click
        if (
            before
            and ev["button"] == before[2]["button"]
            and self._clock() - before[0] <= DOUBLE
            and _near(ev, before[2])
        ):
            self._click = None
            self._emit({**before[1], "kind": "dblclick"})
            return
        self.flush()
        seen = self._hover
        if seen and _near(ev, {"x": seen[1], "y": seen[2]}) and self._age(seen[0]) < HOVER_AGE:
            node, element = seen[3], seen[4]
        else:
            node = self._at(ev)
            element = self._element(node, ev) if node else None
        self._last = node
        step = {"kind": "click", "element": element}
        if ev["button"] != "LEFT":
            step["button"] = ev["button"]
        self._click = (self._clock(), step, ev)

    def _wheel(self, ev: dict[str, Any]) -> None:
        if not self._wanted(ev):
            return
        direction = "UP" if ev["delta"] > 0 else "DOWN"
        if self._scroll and self._scroll["direction"] == direction:
            self._scroll["ticks"] += 1
        else:
            self.flush()
            node = self._at(ev)
            if node is None:
                return
            element = self._element(node, ev)
            element.pop("offset", None)
            self._scroll = {
                "kind": "scroll", "element": element, "direction": direction, "ticks": 1,
            }  # fmt: skip
        self._scroll_at = self._clock()

    # -- keyboard --

    def _key(self, ev: dict[str, Any]) -> None:
        self._flush_click()
        self._flush_scroll()
        keys = ev["keys"]
        if not self._typed:
            self._secret, self._typed_in = self._focused(ev)
        self._typed_at = self._clock()
        if keys == "<Backspace>" and self._typed and not self._typed[-1].startswith("<"):
            self._typed.pop()
            return
        self._typed.append(keys)
        if keys.startswith("<"):  # it may move the focus, close or open something
            self._flush_typed()
            self._last = None

    def _focused(self, ev: dict[str, Any]) -> tuple[bool, dict[str, Any] | None]:
        """What the typed text goes to, and whether it must not be recorded."""
        if self._last is not None and _get(self._last, "IsFocused") is True:
            return _secret(self._last), self._element(self._last, None)
        for found in self._ask({"focus": int(ev["pid"])}, FOCUS_SECONDS):
            snap = found["element"]
            return found["secret"], {**snap, "matches": self._matches(found["id"], _snap(snap))}
        return True, None

    # -- finished steps --

    def _flush_click(self) -> None:
        if self._click:
            step, self._click = self._click[1], None
            self._emit(step)

    def _flush_typed(self) -> None:
        typed, self._typed = self._typed, []
        if not typed:
            return
        step: dict[str, Any] = {"kind": "type", "element": self._typed_in}
        if not self._secret or typed == [typed[-1]] and typed[0].startswith("<"):
            self._emit({**step, "text": "".join(typed)})
            return
        # A password: that it was typed is recorded, never what.
        self._emit({**step, "secret": True})
        if typed[-1].startswith("<"):
            self._emit({**step, "text": typed[-1]})

    def _flush_scroll(self) -> None:
        if self._scroll:
            step, self._scroll = self._scroll, None
            self._emit(step)

    def _age(self, then: float) -> float:
        return self._clock() - then

    # -- elements --

    def _element(self, node: Any, ev: dict[str, Any] | None) -> dict[str, Any]:
        snap = snapshot(node)
        out: dict[str, Any] = {**asdict(snap), "matches": self._matches(node.runtime_id, snap)}
        if ev and node.role in _AREAS and (box := _get(node, "Bounds")) is not None:
            out["offset"] = [int(ev["x"] - box.x), int(ev["y"] - box.y)]
        return out

    def _matches(self, me: str, snap: DesktopElementSnapshot) -> dict[str, list[int]]:
        """How many elements each of the best selectors finds now, and which of them (from 1)
        is this one; stops when one finds only this element."""
        best = [c.value for c in synthesise_desktop_selectors(snap)[:CHECKED]]
        return {
            a["selector"]: [len(a["ids"]), a["ids"].index(me) + 1]
            for a in self._ask({"selectors": best}, CHECK_SECONDS)
            if me in a["ids"]  # else it is gone meanwhile: the selector stays, unchecked
        }


def _secret(node: Any) -> bool:
    return _get(node, "IsPassword", "native") is True


def _snap(raw: dict[str, Any]) -> DesktopElementSnapshot:
    return DesktopElementSnapshot(
        **{**raw, "ancestors": [DesktopAncestor(**a) for a in raw["ancestors"]]}
    )


def answer(runtime: Any, request: dict[str, Any]) -> Iterator[dict[str, Any]]:
    """What the search process says to a request of `Recorder`."""
    runtime.clear_cache()  # it keeps the list of windows from the first look
    if "focus" in request:
        node = runtime.evaluate_single(
            f"/app:Application[@ProcessId={request['focus']}]//*[@IsFocused=true()]"
        )
        if node:
            snap = asdict(snapshot(node))
            yield {"element": snap, "secret": _secret(node), "id": node.runtime_id}
    for selector in request.get("selectors", ()):
        ids = [n.runtime_id for n in runtime.evaluate(selector)]
        yield {"selector": selector, "ids": ids}
        if len(ids) == 1:
            return


class Search:
    """The search process: asked one thing at a time, ended when it takes too long."""

    def __init__(self, command: list[str]) -> None:
        self._command = command
        self._start()

    def _start(self) -> None:
        self._process = subprocess.Popen(
            self._command,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            text=True,
            encoding="utf-8",
        )
        self._lines: queue.SimpleQueue = queue.SimpleQueue()
        threading.Thread(target=self._read, args=(self._process, self._lines), daemon=True).start()

    @staticmethod
    def _read(process: subprocess.Popen, lines: queue.SimpleQueue) -> None:
        for line in process.stdout or ():
            lines.put(json.loads(line))
        lines.put(None)

    def ask(self, request: dict[str, Any], seconds: float) -> list[dict[str, Any]]:
        """The answers that came in time."""
        answers: list[dict[str, Any]] = []
        until = time.monotonic() + seconds
        try:
            assert self._process.stdin
            self._process.stdin.write(json.dumps(request) + "\n")
            self._process.stdin.flush()
            while (line := self._lines.get(timeout=max(0.0, until - time.monotonic()))) != {}:
                if line is None:
                    raise OSError("the search process ended")
                answers.append(line)
        except (OSError, queue.Empty):
            self._process.kill()
            self._start()
        return answers


def _near(a: dict[str, Any], b: dict[str, Any]) -> bool:
    return abs(a["x"] - b["x"]) <= NEAR and abs(a["y"] - b["y"]) <= NEAR


# --- Windows --------------------------------------------------------------------------------


def _say(event: dict[str, Any]) -> None:
    sys.stdout.write(json.dumps(event, ensure_ascii=False) + "\n")
    sys.stdout.flush()


def _end_with_stdin() -> None:
    """End this process when the one that started it closes the pipe or is gone."""
    import os

    def wait() -> None:
        sys.stdin.buffer.read()
        os._exit(0)

    threading.Thread(target=wait, daemon=True).start()


def hook() -> None:  # pragma: no cover - needs a Windows desktop
    """The hook process: raw input events as JSON lines."""
    import ctypes
    from ctypes import wintypes as w

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    lresult = ctypes.c_ssize_t
    proc = ctypes.WINFUNCTYPE(lresult, ctypes.c_int, w.WPARAM, w.LPARAM)

    class Mouse(ctypes.Structure):
        _fields_ = [("pt", w.POINT), ("data", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD),
                    ("extra", ctypes.c_void_p)]  # fmt: skip

    class Key(ctypes.Structure):
        _fields_ = [("vk", w.DWORD), ("scan", w.DWORD), ("flags", w.DWORD), ("time", w.DWORD),
                    ("extra", ctypes.c_void_p)]  # fmt: skip

    for name, result, args in (
        ("SetWindowsHookExW", w.HHOOK, [ctypes.c_int, proc, w.HINSTANCE, w.DWORD]),
        ("CallNextHookEx", lresult, [w.HHOOK, ctypes.c_int, w.WPARAM, w.LPARAM]),
        ("WindowFromPoint", w.HWND, [w.POINT]),
        ("GetAncestor", w.HWND, [w.HWND, w.UINT]),
        ("GetForegroundWindow", w.HWND, []),
        ("GetWindowThreadProcessId", w.DWORD, [w.HWND, ctypes.POINTER(w.DWORD)]),
        ("GetClassNameW", ctypes.c_int, [w.HWND, w.LPWSTR, ctypes.c_int]),
        ("GetKeyboardLayout", w.HANDLE, [w.DWORD]),
        ("GetKeyState", ctypes.c_short, [ctypes.c_int]),
        ("SetProcessDpiAwarenessContext", w.BOOL, [ctypes.c_void_p]),
        ("ToUnicodeEx", ctypes.c_int, [w.UINT, w.UINT, ctypes.c_char_p, w.LPWSTR, ctypes.c_int,
                                       w.UINT, w.HANDLE]),
    ):  # fmt: skip
        function = getattr(user32, name)
        function.restype, function.argtypes = result, args
    kernel32.GetModuleHandleW.restype = w.HMODULE
    kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]
    user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))  # real pixels on every monitor

    raw: queue.SimpleQueue = queue.SimpleQueue()
    buttons = {0x0201: "LEFT", 0x0204: "RIGHT", 0x0207: "MIDDLE"}

    @proc
    def on_mouse(code: int, message: int, pointer: int) -> int:
        if code == 0:
            m = ctypes.cast(pointer, ctypes.POINTER(Mouse)).contents
            if message in buttons:
                raw.put(("down", m.pt.x, m.pt.y, buttons[message]))
            elif message == 0x020A:
                raw.put(("wheel", m.pt.x, m.pt.y, ctypes.c_short(m.data >> 16).value))
            elif message == 0x0200:
                raw.put(("move", m.pt.x, m.pt.y, None))
        return user32.CallNextHookEx(None, code, message, pointer)

    @proc
    def on_key(code: int, message: int, pointer: int) -> int:
        if code == 0:
            k = ctypes.cast(pointer, ctypes.POINTER(Key)).contents
            raw.put(("key", k.vk, k.scan, not k.flags & 0x80))
        return user32.CallNextHookEx(None, code, message, pointer)

    def owner(hwnd: Any) -> dict[str, Any]:
        root = user32.GetAncestor(hwnd, 2) or hwnd
        pid, cls = w.DWORD(), ctypes.create_unicode_buffer(64)
        user32.GetWindowThreadProcessId(root, ctypes.byref(pid))
        user32.GetClassNameW(root, cls, 64)
        return {"pid": pid.value, "cls": cls.value}

    def char(vk: int, scan: int, shift: bool, altgr: bool) -> str | tuple[str, str]:
        state = bytearray(256)
        if shift:
            state[0x10] = 0x80
        if altgr:
            state[0x11] = state[0x12] = 0x80
        state[0x14] = user32.GetKeyState(0x14) & 1
        thread = user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), None)
        out = ctypes.create_unicode_buffer(8)
        # Flag 4: leave the keyboard's own state (a waiting accent) alone.
        n = user32.ToUnicodeEx(
            vk, scan, bytes(state), out, 8, 4, user32.GetKeyboardLayout(thread)
        )  # fmt: skip
        return ("dead", out.value[:1]) if n < 0 else out.value[:n]

    def work() -> None:
        keys, moved = Keys(char), 0.0
        rest: tuple | None = None
        while True:
            try:
                item = raw.get(timeout=0.05)
            except queue.Empty:
                item = None
            if item and item[0] == "move":
                rest, moved = item, time.monotonic()
                continue
            if item is None:
                if rest and time.monotonic() - moved > 0.04:  # the mouse rests here
                    x, y = rest[1], rest[2]
                    rest = None
                    _say({"kind": "move", "x": x, "y": y,
                          **owner(user32.WindowFromPoint(w.POINT(x, y)))})  # fmt: skip
                continue
            if item[0] == "key":
                if typed := keys.feed(*item[1:]):
                    _say({"kind": "key", "keys": typed, **owner(user32.GetForegroundWindow())})
                continue
            kind, x, y, what = item
            rest = None
            _say({"kind": kind, "x": x, "y": y, "button" if kind == "down" else "delta": what,
                  **owner(user32.WindowFromPoint(w.POINT(x, y)))})  # fmt: skip

    module = kernel32.GetModuleHandleW(None)
    hooks = [
        user32.SetWindowsHookExW(14, on_mouse, module, 0),
        user32.SetWindowsHookExW(13, on_key, module, 0),
    ]
    if not all(hooks):
        raise ctypes.WinError(ctypes.get_last_error())
    threading.Thread(target=work, daemon=True).start()
    _say({"kind": "ready"})
    message = w.MSG()
    while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
        pass


def _processes() -> tuple[Callable[[], int], Callable[[int], tuple[str, float]]]:
    """(process of the foreground window, (program file, start time) of a process)."""
    import ctypes
    from ctypes import wintypes as w

    user32, kernel32 = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32")
    user32.GetForegroundWindow.restype = w.HWND
    user32.GetWindowThreadProcessId.argtypes = [w.HWND, ctypes.POINTER(w.DWORD)]
    kernel32.OpenProcess.restype = w.HANDLE
    kernel32.OpenProcess.argtypes = [w.DWORD, w.BOOL, w.DWORD]
    kernel32.CloseHandle.argtypes = [w.HANDLE]
    kernel32.GetProcessTimes.argtypes = [w.HANDLE] + [ctypes.POINTER(w.FILETIME)] * 4
    kernel32.QueryFullProcessImageNameW.argtypes = [w.HANDLE, w.DWORD, w.LPWSTR,
                                                    ctypes.POINTER(w.DWORD)]  # fmt: skip

    def foreground() -> int:
        pid = w.DWORD()
        user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value

    def info(pid: int) -> tuple[str, float]:
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return "", 0.0
        try:
            times = [w.FILETIME() for _ in range(4)]
            kernel32.GetProcessTimes(handle, *map(ctypes.byref, times))
            ticks = (times[0].dwHighDateTime << 32) + times[0].dwLowDateTime
            name, size = ctypes.create_unicode_buffer(1024), w.DWORD(1024)
            kernel32.QueryFullProcessImageNameW(handle, 0, name, ctypes.byref(size))
            file = name.value.rsplit("\\", 1)[-1].lower()
            return file, ticks / 1e7 - 11644473600  # FILETIME counts from 1601
        finally:
            kernel32.CloseHandle(handle)

    return foreground, info


def chooser(
    program: list[str] | None,
    own: int,
    since: float,
    info: Callable[[int], tuple[str, float]],
) -> Callable[[dict[str, Any]], bool]:
    """Whether an event belongs to the recording (see the module's text). `own`: the process
    in the foreground at the start, the browser that shows RoboScope."""
    file = re.split(r"[\\/]", program[0])[-1].lower() if program else ""
    file = file if not file or "." in file else f"{file}.exe"
    known: dict[int, bool] = {}

    def wanted(ev: dict[str, Any]) -> bool:
        pid = ev.get("pid", 0)
        if not pid or pid == own or ev.get("cls") in _SHELL:
            return False
        if not file:
            return True
        if pid not in known:
            name, started = info(pid)
            # Store apps show their window through ApplicationFrameHost.
            known[pid] = name in (file, "applicationframehost.exe") or started >= since - 1
        return known[pid]

    return wanted


def show(
    runtime: Any,
    since: float,
    info: Callable[[int], tuple[str, float]],
    clock: Callable[[], float] = time.monotonic,
    sleep: Callable[[float], None] = time.sleep,
) -> bool:
    """Bring the window of the program started at `since` to the front, once it is there:
    Windows opens what a background service starts behind the browser. Some programs hand
    over to one that already runs and show no window of their own."""
    until = clock() + SHOW_SECONDS
    while clock() < until:
        runtime.clear_cache()
        for app in runtime.evaluate("/app:Application"):
            try:
                pid = app.attribute("ProcessId")
                window = None
                if info(pid)[1] >= since - 1:
                    window = runtime.evaluate_single(f"/app:Application[@ProcessId={pid}]/Window")
                if window:
                    runtime.bring_to_front(window)
                    return True
            except Exception:  # noqa: S112 - gone meanwhile, or not allowed to look
                continue
        sleep(0.2)
    return False


def search() -> None:  # pragma: no cover - needs a Windows desktop
    """The search process: a request per line, its answers, and an empty one as the end."""
    from platynui_native import Runtime

    runtime = Runtime()
    for line in sys.stdin:
        try:
            for found in answer(runtime, json.loads(line)):
                _say(found)
        except Exception as exc:  # an element went away: what was found so far counts
            print(f"search: {exc}", file=sys.stderr, flush=True)
        _say({})


def main() -> None:  # pragma: no cover - needs a Windows desktop
    options = json.loads(sys.argv[1])
    program: list[str] | None = options.get("program") or None
    from platynui_native import Runtime

    foreground, info = _processes()
    own, since = foreground(), time.time()
    this = [sys.executable, "-X", "utf8", "-m", "src.recording.desktop_capture"]
    hooks = subprocess.Popen(
        [*this, "--hook"],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    )
    events: queue.SimpleQueue = queue.SimpleQueue()

    def read() -> None:
        for line in hooks.stdout or ():
            events.put(json.loads(line))
        events.put(None)

    if json.loads((hooks.stdout and hooks.stdout.readline()) or "{}").get("kind") != "ready":
        raise RuntimeError("Windows did not allow the mouse and keyboard hooks")
    threading.Thread(target=read, daemon=True).start()
    runtime = Runtime()
    recorder = Recorder(
        runtime, _say, chooser(program, own, since, info), Search([*this, "--search"]).ask
    )
    if program:
        subprocess.Popen(program, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL)
        _say({"kind": "start", "program": program})
        show(runtime, since, info)
    _say({"kind": "ready"})
    while True:
        try:
            event = events.get(timeout=0.1)
        except queue.Empty:
            recorder.tick()
            continue
        if event is None:
            raise RuntimeError("the input hooks ended")
        if event["kind"] == "move" and not events.empty():
            continue  # already moved on, or clicked: the click looks for itself
        recorder.tick()
        recorder.feed(event)


if __name__ == "__main__":  # pragma: no cover
    if sys.argv[1] == "--search":
        search()
    else:
        _end_with_stdin()
        hook() if sys.argv[1] == "--hook" else main()
