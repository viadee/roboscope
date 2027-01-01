"""The right-click menu: its catalog and the script. That every entry works is proven by
`test_v2_recorder_checks_e2e.py`, which records and replays each one."""

from __future__ import annotations

from src.recording.context_menu_script import ACTIONS, CATALOG, CONTEXT_MENU_SCRIPT
from src.recording.robot_emit import _GLOBAL_KEYWORDS, _TARGETED_KEYWORDS


def test_ids_are_unique() -> None:
    assert len(ACTIONS) == sum(len(entries) for entries in CATALOG.values())


def test_the_emitter_knows_whether_a_keyword_needs_an_element() -> None:
    for entry in ACTIONS.values():
        known = _TARGETED_KEYWORDS if entry["targeted"] else _GLOBAL_KEYWORDS
        assert entry["keyword"] in known, entry["id"]


def test_an_entry_that_asks_says_what_for() -> None:
    for entry in ACTIONS.values():
        assert ("ask" in entry) == ("prompt" in entry) == entry["label"].endswith("…"), entry["id"]


def test_no_browser_dialogs() -> None:
    # Playwright closes prompt / alert / confirm at once: the user never sees them.
    for dialog in ("window.prompt", "alert(", "confirm("):
        assert dialog not in CONTEXT_MENU_SCRIPT


def test_the_page_does_not_get_the_keywords() -> None:
    assert '"keyword"' not in CONTEXT_MENU_SCRIPT


def test_accessible_and_branded() -> None:
    assert 'setAttribute("role", "menu")' in CONTEXT_MENU_SCRIPT
    assert 'setAttribute("role", "menuitem")' in CONTEXT_MENU_SCRIPT
    assert 'aria-label", "RoboScope Recorder actions"' in CONTEXT_MENU_SCRIPT
    assert "#D4883E" in CONTEXT_MENU_SCRIPT
