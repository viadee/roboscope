"""A look at a Windows program for the assistant, in a process of its own (`desktop`):
PlatynUI blocks the whole of Python while a program does not answer, so the server
starts this per look and ends it when it takes too long.

`python -m src.assistant.desktop_look '{"programs": [...], "shot": path, "wait": seconds}'`
prints one JSON object: `{"text": ..., "shot": bool}` or `{"error": ...}`.
"""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

from src.recording.desktop_capture import _get, _secret, snapshot
from src.recording.desktop_selector_synthesis import synthesise_desktop_selectors

LIMIT = 150  # elements shown
SEEN = 1500  # and walked through
SECONDS = 12.0
CHARS = 100  # of a value
# Frame parts and scroll bars: every window has them, no test needs them.
_SKIPPED = {"TitleBar", "ScrollBar", "Thumb"}
_PLAIN = {"Pane", "Group", "Custom", "Separator", "Image"}  # said only with a name or an id


def _line(node: Any, selector: str, depth: int) -> str:
    said = [node.role]
    if node.name:
        said.append(json.dumps(node.name[:CHARS], ensure_ascii=False))
    if _secret(node):
        said.append("(password, its text is not read)")
    elif node.role in ("Edit", "ComboBox", "Document", "Spinner"):
        said.append(
            f"holds {json.dumps(str(_get(node, 'Text') or '')[:CHARS], ensure_ascii=False)}"
        )
    if (toggled := _get(node, "ToggleState")) is not None:
        said.append(f"toggle: {toggled}")
    if _get(node, "IsSelected") is True:
        said.append("selected")
    if _get(node, "IsEnabled") is False:
        said.append("disabled")
    if _get(node, "IsFocused") is True:
        said.append("has the keyboard")
    return f"{'  ' * depth}{' '.join(said)}\n{'  ' * depth}  -> {selector}"


def look(runtime: Any, programs: list[str], clock=time.monotonic) -> tuple[str, list[Any]]:
    """What the windows of `programs` (application names) show: a line per element with a
    selector that finds only it, and the windows."""
    wanted = {p.lower() for p in programs}
    until, seen, cut = clock() + SECONDS, 0, False
    found: list[tuple[Any, str, int]] = []
    windows: list[Any] = []

    def walk(node: Any, depth: int) -> None:
        nonlocal seen, cut
        for child in node.children():
            seen += 1
            if cut or len(found) >= LIMIT or seen > SEEN or clock() > until:
                cut = True
                return
            if child.role in _SKIPPED:
                continue
            here = depth
            hidden = _get(child, "IsOffscreen", "native") is True
            if not hidden and (child.role not in _PLAIN or child.name or _get(child, "Id")):
                best = synthesise_desktop_selectors(snapshot(child))
                if best:
                    found.append((child, best[0].value, depth))
                    here += 1
            walk(child, here)

    for app in runtime.evaluate("/app:Application"):
        if (app.name or "").lower() not in wanted:
            continue
        for window in app.children():
            windows.append(window)
        walk(app, 0)
    # The same selector for several elements: numbered in the tree's order, as XPath does.
    # ponytail: counts the elements walked through; a hidden twin before one would shift it.
    counts: dict[str, int] = {}
    for _, selector, _ in found:
        counts[selector] = counts.get(selector, 0) + 1
    at: dict[str, int] = {}
    lines = []
    for node, selector, depth in found:
        if counts[selector] > 1:
            at[selector] = at.get(selector, 0) + 1
            selector = f"({selector})[{at[selector]}]"
        lines.append(_line(node, selector, depth))
    if cut:
        lines.append("[Cut: the program shows more than this.]")
    return "\n".join(lines), windows


def main() -> None:  # pragma: no cover - needs a Windows desktop
    asked = json.loads(sys.argv[1])
    from platynui_native import Runtime

    runtime = Runtime()
    until = time.monotonic() + asked.get("wait", 0)
    while True:  # a program that was just started has no window yet
        runtime.clear_cache()
        text, windows = look(runtime, asked["programs"])
        if windows or time.monotonic() > until:
            break
        time.sleep(0.3)
    shot = False
    if windows:
        try:
            runtime.bring_to_front(windows[0])
            time.sleep(0.2)
            Path(asked["shot"]).write_bytes(runtime.screenshot(_get(windows[0], "Bounds")))
            shot = True
        except Exception as exc:  # a locked or disconnected screen shows no picture
            print(f"screenshot: {exc}", file=sys.stderr)
    print(json.dumps({"text": text, "windows": len(windows), "shot": shot}))


if __name__ == "__main__":  # pragma: no cover
    main()
