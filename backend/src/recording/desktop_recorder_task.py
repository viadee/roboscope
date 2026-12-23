"""Windows desktop recorder task: runs `desktop_capture` and queues its steps.

Mirrors the web `v2_recorder_task.py` shape: a dedicated thread entry point, the
same command queue and the same lifecycle events, so the live view needs no
second protocol. Everything that touches Windows happens in the processes of
`desktop_capture`; `translate_uia_event` is pure and tested on any host.
"""

from __future__ import annotations

import json
import logging
import subprocess
import sys
import threading
from datetime import UTC
from pathlib import Path
from typing import Any

# FK resolution for fresh background-thread DB sessions (CLAUDE.md).
import src.auth.models  # noqa: F401
import src.repos.models  # noqa: F401
from src.recording.desktop_selector_synthesis import (
    DesktopAncestor,
    DesktopElementSnapshot,
    synthesise_desktop_selectors,
)
from src.recording.models import RecordingSession, RecordingStatus
from src.recording.selector_schema import RecordedCommand, SelectorCandidate
from src.recording.v2_command_queue import (
    LifecycleEvent,
    enqueue_command,
    enqueue_lifecycle,
    finalize_session,
    tear_down_session,
)

logger = logging.getLogger("roboscope.recording.desktop_recorder")

# Per-session stop signal — same registry shape as the web task.
_stop_signals: dict[int, threading.Event] = {}


def signal_stop_desktop(session_id: int) -> bool:
    evt = _stop_signals.get(session_id)
    if evt is not None:
        evt.set()
        return True
    return False


def is_desktop_session_active(session_id: int) -> bool:
    return session_id in _stop_signals


# ---------------------------------------------------------------------------
# Translator — pure function, testable on any OS.
# ---------------------------------------------------------------------------


# Keywords of Library PlatynUI.BareMetal, and of Process for the start.
_UIA_KIND_TO_KEYWORD: dict[str, str] = {
    "start": "Start Process",
    "click": "Pointer Click",
    "dblclick": "Pointer Multi Click",
    "scroll": "Pointer Scroll",
    "type": "Keyboard Type",
}
# The environment variable a recorded password is read from at replay.
PASSWORD = "%{PASSWORD}"
# PlatynUI brings the window to the front before each step, and Windows closes an open
# menu or drop-down list then, or never shows it: such a step goes without.
_POPUPS = {"Menu", "MenuItem", "ComboBox"}


def _element_from_uia_payload(raw: dict[str, Any] | None) -> DesktopElementSnapshot | None:
    if not raw:
        return None
    ancestors = [
        DesktopAncestor(
            control_type=a.get("control_type", ""),
            automation_id=a.get("automation_id"),
            name=a.get("name"),
            namespace=a.get("namespace") or "control",
        )
        for a in (raw.get("ancestors") or [])
    ]
    return DesktopElementSnapshot(
        control_type=raw.get("control_type", ""),
        automation_id=raw.get("automation_id"),
        name=raw.get("name"),
        class_name=raw.get("class_name"),
        ancestors=ancestors,
        namespace=raw.get("namespace") or "control",
        application=raw.get("application"),
    )


def _checked(
    candidates: list[SelectorCandidate], matches: dict[str, list[int]]
) -> list[SelectorCandidate]:
    """What the capture found out about the selectors in the running application: one that
    finds only this element goes first, one that finds several is narrowed to its place."""
    checked = []
    for cand in candidates:
        count, place = matches.get(cand.value) or (0, 0)
        change: dict[str, Any] = {}
        if count == 1:
            change = {"verified_unique": True}
        elif count > 1 and place:
            change = {
                "value": f"({cand.value})[{place}]",
                "quality_score": max(0, cand.quality_score - 15),
            }
        checked.append(cand.model_copy(update=change))
    return sorted(checked, key=lambda c: (c.verified_unique, c.quality_score), reverse=True)


def translate_uia_event(payload: dict[str, Any], index: int) -> RecordedCommand | None:
    """Return a RecordedCommand for a step of `desktop_capture`, or None.

    Payload shape:

        {
          "kind": "start" | "click" | "dblclick" | "scroll" | "type",
          "element": {control_type, namespace, application, automation_id, name,
                      class_name, ancestors: [...],
                      matches: {selector: [found, place]}, offset: [x, y]},
          "program": [...]             # start
          "button": "RIGHT"            # click, only when not the left one
          "direction", "ticks"         # scroll
          "text": <str> | "secret": True   # type: a keyboard sequence, or a password
        }
    """
    kind = payload.get("kind")
    if not isinstance(kind, str) or kind not in _UIA_KIND_TO_KEYWORD:
        return None

    raw = payload.get("element") or {}
    el = _element_from_uia_payload(raw)
    candidates = _checked(synthesise_desktop_selectors(el), raw.get("matches") or {}) if el else []

    args: dict[str, Any] = {}
    if kind == "start":
        args["program"] = [str(p) for p in payload.get("program") or []]
    elif kind == "type":
        text = PASSWORD if payload.get("secret") else payload.get("text")
        if not isinstance(text, str) or not text:
            return None
        args["text"] = text
    elif kind == "scroll":
        args |= {"direction": payload.get("direction"), "ticks": payload.get("ticks")}
    else:
        if payload.get("button"):
            args["button"] = payload["button"]
        if offset := raw.get("offset"):
            args |= {"x": offset[0], "y": offset[1]}

    if el and (
        el.control_type == "MenuItem" or any(a.control_type in _POPUPS for a in el.ancestors)
    ):
        args["activate"] = False

    return RecordedCommand(
        index=index,
        keyword=_UIA_KIND_TO_KEYWORD[kind],
        args=args,
        selector_candidates=candidates,
        active_candidate_index=0,
    )


# ---------------------------------------------------------------------------
# Entry point — blocking, dispatched via task_executor.
# ---------------------------------------------------------------------------


def run_desktop_recorder_session(session_id: int, program: list[str] | None = None) -> None:
    """Start the Windows recorder for a session; `program`: what it starts and
    records alone. No-ops on non-Windows
    hosts so this codepath is importable everywhere."""
    if not sys.platform.startswith("win"):
        logger.warning(
            "desktop_windows recorder dispatched on non-Windows host — no-op for session %d",
            session_id,
        )
        _mark_status(session_id, RecordingStatus.FAILED, "desktop recorder requires Windows")
        finalize_session(session_id)
        tear_down_session(session_id)
        return

    stop_event = threading.Event()
    _stop_signals[session_id] = stop_event

    try:
        _desktop_loop(session_id, stop_event, program)
    except Exception as exc:
        logger.exception("desktop recorder session %d crashed", session_id)
        _mark_status(session_id, RecordingStatus.FAILED, f"recorder crashed: {exc}")
        enqueue_lifecycle(session_id, LifecycleEvent(phase="browser_crashed", message=str(exc)))
    finally:
        _stop_signals.pop(session_id, None)
        finalize_session(session_id)
        tear_down_session(session_id)


def _desktop_loop(
    session_id: int, stop_event: threading.Event, program: list[str] | None = None
) -> None:
    """Run `desktop_capture` until the user stops, and queue what it reports."""
    enqueue_lifecycle(session_id, LifecycleEvent(phase="browser_starting"))
    capture = subprocess.Popen(
        [sys.executable, "-X", "utf8", "-m", "src.recording.desktop_capture",
         json.dumps({"program": program})],
        cwd=Path(__file__).resolve().parents[2],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )  # fmt: skip
    errors: list[str] = []

    def read_errors() -> None:
        for line in capture.stderr or ():
            logger.warning("desktop capture: %s", line.rstrip())
            errors[:] = [*errors[-4:], line.strip()]

    def read() -> None:
        index = 0
        for line in capture.stdout or ():
            try:
                payload = json.loads(line)
                if payload.get("kind") == "ready":
                    enqueue_lifecycle(session_id, LifecycleEvent(phase="browser_ready"))
                    continue
                cmd = translate_uia_event(payload, index)
                if cmd is not None:
                    index += 1
                    enqueue_command(session_id, cmd)
            except Exception:
                logger.exception("desktop recorder translate failed")
        stop_event.set()  # it ended by itself: the wait below looks why

    readers = [threading.Thread(target=t, daemon=True) for t in (read, read_errors)]
    for t in readers:
        t.start()
    stop_event.wait()
    try:
        code = capture.wait(timeout=1) if not readers[0].is_alive() else None
    except subprocess.TimeoutExpired:
        code = None
    if capture.stdin:
        capture.stdin.close()  # both capture processes end with it
    try:
        capture.wait(timeout=5)
    except subprocess.TimeoutExpired:
        capture.kill()
    if code:
        readers[1].join(timeout=2)
        raise RuntimeError(errors[-1] if errors else f"the desktop capture ended with {code}")
    _mark_status(session_id, RecordingStatus.COMPLETED)


def _mark_status(session_id: int, status: str, message: str | None = None) -> None:
    from datetime import datetime

    from src.database import get_sync_session

    try:
        with get_sync_session() as db:
            row = db.get(RecordingSession, session_id)
            if row is None:
                return
            row.status = status
            if message:
                row.error_message = message[:2000]
            row.finished_at = datetime.now(UTC)
            db.commit()
    except Exception:
        logger.exception("desktop recorder: failed to mark session %d as %s", session_id, status)
