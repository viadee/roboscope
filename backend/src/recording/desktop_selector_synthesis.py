"""Story D.3 — desktop-recorder selector synthesis (Windows UIA tree).

Mirrors Story S.2's web-synthesis surface but over Windows UI Automation
element properties instead of DOM attributes. The caller
(`desktop_capture`) produces a `DesktopElementSnapshot`; this module writes
the locators as PlatynUI's XPath, each complete in its `value`, and scores
the variants per AR-8 desktop rubric:

  AutomationId  > Name  > ClassName  > XPath-over-UIA  > ancestor-chain

Desktop candidates use the `automation_id`, `uia_name`, `uia_class_name`,
`xpath` strategies from SelectorStrategy (shared with web). The
editor's SelectorPicker (Story S.4) already renders these — the i18n
labels shipped in `recorder.selector.strategy.automation_id` etc.

Pure function, no DB, no UIA runtime. Testable on any host.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from src.recording.selector_schema import SelectorCandidate

_AUTOGEN_VALUE = re.compile(r"^[A-Za-z0-9_-]{20,}$")


def _looks_autogen(value: str) -> bool:
    if len(value) < 20 or not _AUTOGEN_VALUE.match(value):
        return False
    has_lower = any(c.islower() for c in value)
    has_upper = any(c.isupper() for c in value)
    has_digit = any(c.isdigit() for c in value)
    return sum([has_lower, has_upper, has_digit]) >= 2


def _cap(score: int) -> int:
    return max(0, min(100, score))


@dataclass
class DesktopAncestor:
    """Minimal parent info for ancestor-chain locators on UIA elements."""

    control_type: str
    automation_id: str | None = None
    name: str | None = None
    namespace: str = "control"


@dataclass
class DesktopElementSnapshot:
    """Serialisable Windows UIA element snapshot.

    `control_type` is PlatynUI's role, the UIA control type (e.g. "Button",
    "Edit"). `name` is the UIA Name property (accessible name). The
    ancestor chain runs from the window to the parent, without the application.
    """

    control_type: str
    automation_id: str | None = None
    name: str | None = None
    class_name: str | None = None
    ancestors: list[DesktopAncestor] = field(default_factory=list)
    namespace: str = "control"
    application: str | None = None


def quoted(value: str) -> str:
    """An XPath string: a quote inside is written twice."""
    return '"' + value.replace('"', '""') + '"'


def _step(control_type: str, namespace: str) -> str:
    """`Button`, but `item:ListItem`: PlatynUI keeps list, tree and tab entries apart."""
    return f"{namespace}:{control_type}" if namespace == "item" else control_type


def _usable(name: str | None) -> bool:
    return bool(name) and len(name or "") <= 100 and "\n" not in (name or "")


def _candidate(strategy: str, value: str, score: int) -> SelectorCandidate:
    return SelectorCandidate(
        strategy=strategy, value=value, quality_score=_cap(score), verified_unique=False
    )


def _root(snap: DesktopElementSnapshot) -> str:
    """The application, not the window: a window's title names the open document. Without
    it a search would walk the tree of every running program (seconds, not milliseconds)."""
    return f"/app:Application[@Name={quoted(snap.application)}]" if snap.application else ""


def _automation_id_candidates(snap: DesktopElementSnapshot) -> list[SelectorCandidate]:
    if not snap.automation_id:
        return []
    # A long number is a window handle: another one at every start (Windows Forms).
    fragile = _looks_autogen(snap.automation_id) or re.fullmatch(r"\d{5,}", snap.automation_id)
    value = f"{_root(snap)}//{_step(snap.control_type, snap.namespace)}"
    return [
        _candidate(
            "automation_id",
            f"{value}[@Id={quoted(snap.automation_id)}]",
            92 - (45 if fragile else 0),
        )
    ]


def _uia_name_candidates(snap: DesktopElementSnapshot) -> list[SelectorCandidate]:
    if not _usable(snap.name):
        return []
    name = snap.name or ""
    score = 75
    # Numeric-only or time-like names are fragile; same penalty family
    # as the web text strategy. Mutually exclusive — a pure numeric
    # name is hit once, not once per regex branch.
    if re.search(r"^\s*\d+\s*$", name):
        score -= 30
    elif re.search(r"\d{2,}|\d{1,2}:\d{2}", name):
        score -= 15
    if snap.control_type == "Window":
        score -= 20  # the title often names the open document
    value = f"{_root(snap)}//{_step(snap.control_type, snap.namespace)}[@Name={quoted(name)}]"
    return [_candidate("uia_name", value, score)]


def _uia_class_name_candidates(snap: DesktopElementSnapshot) -> list[SelectorCandidate]:
    # Windows Forms and WPF put a number of this one start into the class name.
    if not snap.class_name or re.match(r"WindowsForms\d+\.|HwndWrapper\[", snap.class_name):
        return []
    score = 50
    # WPF / WinUI often expose generic-looking classes. Keep them but
    # penalise so AutomationId + Name win.
    if snap.class_name in ("TextBox", "Button", "Window", "Panel"):
        score -= 15
    value = f"{_root(snap)}//{_step(snap.control_type, snap.namespace)}"
    return [
        _candidate("uia_class_name", f"{value}[@native:ClassName={quoted(snap.class_name)}]", score)
    ]


def _uia_xpath_candidates(snap: DesktopElementSnapshot) -> list[SelectorCandidate]:
    """Walk the ancestor chain to produce a locator anchored on the
    nearest stable AutomationId / Name. Absolute control-type chain is
    the always-fragile fallback."""
    out: list[SelectorCandidate] = []
    step = _step(snap.control_type, snap.namespace)
    if _usable(snap.name):
        step += f"[@Name={quoted(snap.name or '')}]"

    for anc in reversed(snap.ancestors):
        if anc.control_type == "Window" and not anc.automation_id:
            break  # its title names the document
        if anc.automation_id and not _looks_autogen(anc.automation_id):
            test, score = f"@Id={quoted(anc.automation_id)}", 70 if _usable(snap.name) else 55
        elif _usable(anc.name):
            test, score = f"@Name={quoted(anc.name or '')}", 65 if _usable(snap.name) else 50
        else:
            continue
        out.append(_candidate("xpath", f"{_root(snap)}//*[{test}]//{step}", score))
        break

    # Absolute control-type chain. Always fragile; last resort.
    chain = [_step(a.control_type, a.namespace) for a in snap.ancestors]
    chain.append(_step(snap.control_type, snap.namespace))
    out.append(_candidate("xpath", f"{_root(snap)}/{'/'.join(chain)}", 22))
    return out


_STRATEGIES = (
    _automation_id_candidates,
    _uia_name_candidates,
    _uia_class_name_candidates,
    _uia_xpath_candidates,
)


_QUALITY_FLOOR = 20


def synthesise_desktop_selectors(
    snap: DesktopElementSnapshot,
) -> list[SelectorCandidate]:
    """Return sorted `SelectorCandidate` list for a UIA element."""
    all_candidates: list[SelectorCandidate] = []
    for strategy_fn in _STRATEGIES:
        try:
            all_candidates.extend(strategy_fn(snap))
        except Exception:
            continue

    filtered = [c for c in all_candidates if c.quality_score >= _QUALITY_FLOOR]
    filtered.sort(
        key=lambda c: (c.verified_unique, c.quality_score),
        reverse=True,
    )
    return filtered
