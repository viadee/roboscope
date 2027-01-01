"""Story W.6 — Robot Framework emitter for Recorder v2 flows.

Pure function: `emit_robot(flow)` → .robot file contents (str). No file I/O,
no DB. The save endpoint composes this with file writing + audit.

Keyword mapping is the 15-keyword set frozen in architecture doc AR-6
(`Browser` library family groups). Future keywords can be added to
_KEYWORD_EMITTERS without breaking existing flows.
"""

from __future__ import annotations

import logging
import re
from typing import Any

from src.recording.selector_schema import (
    RecordedCommand,
    RecordedFlow,
    SelectorCandidate,
)

_logger = logging.getLogger("roboscope.recording.emit")


# Keywords that target an element and therefore need the active selector
# appended as the first argument.
_TARGETED_KEYWORDS = {
    "Click",
    "Double Click",
    "Focus",
    "Hover",
    "Press Keys",
    "Scroll To Element",
    "Take Screenshot",
    "Highlight Elements",
    "Wait For Elements State",
    "Get Element Value",
    "Get Text",
    "Get Attribute",
    "Should Be Equal",
    "Should Contain",
    "Type Text",
    "Type Secret",
    "Get Checkbox State",
}

# Keywords that do not target an element (no selector arg).
_GLOBAL_KEYWORDS = {
    "Go To",
    "Wait Until Network Is Idle",
    "Wait For Condition",
    "Wait For Load State",
}


def _escape_rf_token(s: str) -> str:
    """Escape Robot Framework special characters at the TOKEN level.

    Robot Framework's lexer (space-separated format) treats any token
    that STARTS with `#` as a comment — everything from there to end
    of line is dropped. So a recorded CSS-ID selector `#login-form`
    naively rendered as `Click    #login-form` makes the entire
    Click silently run without arguments.

    Escape sequence is RF-defined: `\\#` → literal `#`. The leading
    backslash is consumed by RF's lexer before the value reaches
    Browser library, so the eventual `page.locator('#login-form')`
    call sees the raw selector unchanged.

    Other RF token-level traps (TAB or 2+ spaces inside the value,
    leading whitespace, literal `\\`) are NOT handled here yet —
    they're rare in recorded selectors / text labels and would
    require per-character escaping that risks over-correction. If a
    new failure mode shows up, extend here.
    """
    if not s:
        return s
    if s.startswith("#"):
        return "\\" + s
    return s


# Strategies that MAY resolve to multiple matches if not unique by ID
# or testid. When the recorder couldn't verify uniqueness (iframe race,
# detached frame at verify time), we wrap the value with `>> nth=0` to
# force a first-match resolution and avoid strict-mode-violation
# crashes at replay. Cosmetic noise, but safer-by-default for the
# real-world Sourcepoint / OneTrust / TCF-banner case where the iframe
# disappears between click and verify.
#
# The wrap is suppressed only when the selector already carries a real nth
# marker. A bare `>>` (chained pierce) / `>>>` (iframe pierce) is NOT a
# disambiguator — a chained selector like `#host >> .inner` can still match
# multiple elements, so it must still get a trailing `>> nth=0` (which
# Browser library applies to the final result of the chain).
_RISKY_UNVERIFIED_STRATEGIES = {"text", "css", "role", "aria"}


def _is_already_disambiguated(value: str) -> bool:
    # H5: only an actual nth marker counts. The old code returned True for any
    # `>>`/`>>>`, so an unverified multi-match chained shadow selector skipped
    # the wrap and crashed Browser-library strict mode at replay.
    return ">> nth=" in value or ":nth-match(" in value or ":nth-of-type(" in value


def _render_selector(cand: SelectorCandidate) -> str:
    """Return the on-disk representation of a selector for a Robot line.

    Browser library selectors are plain strings (it accepts css, xpath,
    text, role, and id= prefixes). We emit `strategy=value` only where
    Browser requires an explicit prefix; otherwise use the raw value.

    Defensive disambiguation: when the candidate is `verified_unique=
    False` AND uses a strategy known to be multi-match-prone (text,
    role, aria, generic css without an id), we append `>> nth=0` so
    Browser library's strict-mode picks the first match deterministically
    instead of raising "locator resolved to N elements". The case this
    catches is the heise.de Sourcepoint banner: `text="Zustimmen"`
    matches 3 elements (button + two paragraphs), the iframe detached
    before the verifier could disambiguate, and the candidate landed
    unverified at slot 0. Without this wrap the recording is unrunnable.
    """
    value = cand.value
    if cand.strategy == "xpath":
        out = f"xpath={value}"
    elif cand.strategy == "text":
        out = value if value.startswith("text=") else f"text={value}"
    else:
        # testid / css / aria / pw_locator / desktop strategies keep
        # their value verbatim — Browser library + test-author both
        # read them clearly.
        out = value

    if (
        not cand.verified_unique
        and cand.strategy in _RISKY_UNVERIFIED_STRATEGIES
        and not _is_already_disambiguated(out)
        # css-with-id is unique enough that wrapping is overkill —
        # `#login-form` rarely matches multiple elements in practice.
        and not (cand.strategy == "css" and "#" in value)
    ):
        out = f"{out} >> nth=0"
    return out


def _iframe_chain_locator(cmd: RecordedCommand) -> str | None:
    """Story RECORDER-FRAMES-2 — compose the iframe-wrapper portion of
    a cross-frame Browser-library locator from `cmd.frame_chain`.

    Each rung in `frame_chain` contributes `selector_candidates[0]`
    (the highest-ranked one, since the list is pre-sorted by
    `verified_unique DESC, quality_score DESC`). Rungs without
    candidates fall back to the legacy `iframe[src*="<host>"]`
    derived from the rung's URL — the same shape the URL-only path
    in `_iframe_locator_from_url` emits, kept here so a partially-
    captured chain (some rungs verified, some not) still produces a
    valid composite locator instead of dropping the entire wrapper.

    Returns the composed prefix `<outer> >>> <inner-iframe>` (no
    trailing separator — the caller adds `>>> <element>` after).
    Returns None when the chain is empty so the caller knows to fall
    back to the legacy URL-only strategy.
    """
    if not cmd.frame_chain:
        return None
    pieces: list[str] = []
    for rung in cmd.frame_chain:
        if rung.selector_candidates:
            pieces.append(rung.selector_candidates[0].value)
        else:
            # Rung without verified candidates — synthesise the
            # legacy URL-based fallback so the chain doesn't break.
            fallback = _iframe_locator_from_url(rung.url) if rung.url else None
            if fallback is None:
                # No URL either (unlikely but possible) — bail out;
                # we can't safely compose a partial chain.
                return None
            pieces.append(fallback)
    return " >>> ".join(pieces)


def _iframe_locator_from_url(frame_url: str) -> str | None:
    """Build a Browser-library iframe locator that targets a frame by
    its host. Returns None if the URL has no usable host (data:, empty,
    parse failure).

    `iframe[src*="<host>"]` matches any iframe whose `src` contains
    the host substring — robust to query-string variation between
    consent flows (Sourcepoint, OneTrust et al. embed
    session/consent-id query params that change every visit).

    Composed at the call site as
    `<iframe-locator> >>> <inner-selector>` (Browser library cross-
    frame piercing dialect). For replay this resolves the iframe by
    src match, descends into its document, then finds the inner
    selector — so a recorded click on a Sourcepoint "Accept all"
    button comes back as something like
    `iframe[src*="message-eu.sp-prod.net"] >>> button.message-component`.
    """
    from urllib.parse import urlparse

    try:
        parsed = urlparse(frame_url)
    except Exception:
        return None
    host = parsed.netloc
    if not host:
        return None
    return f'iframe[src*="{host}"]'


def _escape_page_token(s: str) -> str:
    """A selector or address taken from the page: `${...}` in it is text, never a
    variable (`${{ }}` would even run Python when the test runs)."""
    return _escape_rf_token(re.sub(r"([$@&%])(?=\{)", r"\\\1", s))


def _render_arg(value: object, key: str = "") -> str:
    """Render a keyword argument for a Robot line."""
    if isinstance(value, str):
        if key in ("text", "expected", "keys"):  # as the user typed it
            return _desktop_cell(value, text=bool(re.match(r"\w+=", value)))
        return _escape_page_token(value)
    if isinstance(value, bool):
        return "${TRUE}" if value else "${FALSE}"
    if value is None:
        return "${None}"
    return _escape_rf_token(str(value))


def _emit_command(cmd: RecordedCommand) -> str:
    """Return one indented line of Robot syntax."""
    # Browser library has no `Double Click` keyword.
    double = cmd.keyword == "Double Click"
    parts: list[str] = ["Click With Options" if double else cmd.keyword]

    selector_needed = cmd.keyword in _TARGETED_KEYWORDS
    if selector_needed:
        active = (
            cmd.selector_candidates[cmd.active_candidate_index] if cmd.selector_candidates else None
        )
        if active is None:
            # Targeted keyword without a selector — the previous
            # behavior was to emit `<Keyword>    # WARNING: no
            # selector captured` to make the gap visible in the
            # .robot. Problem: RF parses that as `<Keyword>` with
            # zero args, which crashes Browser-library keywords like
            # `Scroll To Element` at replay with "expected 1
            # argument, got 0". Emit the whole line as a single RF
            # comment instead — the gap is still visible but the
            # test no longer breaks.
            _logger.warning(
                "emit: targeted keyword %r has no selector candidate "
                "(cmd.id=%s, index=%d, frame_url=%s) — emitting as a "
                "comment so replay doesn't crash on a zero-arg call",
                cmd.keyword,
                cmd.id or "<none>",
                cmd.index,
                cmd.frame_url,
            )
            comment_line = (
                f"    # RBSCOPE: dropped {cmd.keyword} — no selector "
                f"captured (cmd.id={cmd.id or '<none>'})"
            )
            return comment_line
        else:
            # User-supplied verbatim override — the SelectorPicker's
            # ✏ edit lets users set this when the auto-composed form
            # is wrong (synthesised iframe rung that doesn't match,
            # unwanted `>> nth=0` for a candidate they know is
            # unique, hand-tuned cross-frame chain). When set, skip
            # the chain + render + nth composition entirely and emit
            # the override as-is. The RF-token escape still runs so a
            # bare-`#`-prefixed override is parsed correctly by RF's
            # lexer.
            if active.effective_override is not None and active.effective_override.strip():
                parts.append(_escape_rf_token(active.effective_override))
            else:
                inner = _render_selector(active)
                # Story RECORDER-FRAMES — events captured inside an iframe
                # carry their originating URL on the command; wrap the
                # inner selector with `iframe[…] >>> ` so the replay
                # locates the right document.
                #
                # Story RECORDER-FRAMES-2 — when `frame_chain` is present,
                # pick each rung's best selector candidate (verified-
                # unique > quality_score) so the user gets the ID-based
                # iframe locator when available, falls back through
                # name/src-exact/src-host/class as appropriate. Old
                # sidecars without `frame_chain` keep using the legacy
                # URL-derived `iframe[src*="<host>"]` strategy.
                chain_prefix = _iframe_chain_locator(cmd)
                if chain_prefix:
                    inner = f"{chain_prefix} >>> {inner}"
                elif cmd.frame_url:
                    legacy = _iframe_locator_from_url(cmd.frame_url)
                    if legacy is not None:
                        inner = f"{legacy} >>> {inner}"
                # RF-token escape — a CSS-ID selector `#login-form` would
                # be parsed as a comment by Robot Framework. The escape
                # `\#login-form` is consumed by RF's lexer before the
                # value reaches Browser library.
                parts.append(_escape_page_token(inner))
        if cmd.keyword == "Take Screenshot":
            parts[-1] = f"selector={parts[-1]}"  # its first argument is the file name

    # Ordered args by convention: `url` first for navigation, `text` for
    # type/assert, `state` for wait, generic `value` last.
    ordered = (
        "url",
        "operator",
        "text",
        "value",
        "key",
        "state",
        "attribute_name",
        "expected",
        "ms",
    )
    for key in ordered:
        if key in cmd.args:
            parts.append(_render_arg(cmd.args[key], key))

    # Any remaining args (extensibility for stretch keywords).
    for key, val in cmd.args.items():
        if key not in ordered and key != "wait_until":
            parts.append(_render_arg(val, key))

    if double:
        parts.append("clickCount=2")

    # M2: every `Go To` (not just the synthesised initial `New Page`) gets
    # wait_until=domcontentloaded. RF Browser's `Go To` defaults to
    # wait_until=load, which waits for every ad/tracker subresource and
    # routinely exceeds the 10s timeout on real-world pages even when the
    # page is interactive — so a recording that navigates more than once
    # would hang at replay on the second navigation. Honour an explicit
    # wait_until from the recording if present.
    if cmd.keyword == "Go To":
        wu = cmd.args.get("wait_until") or "domcontentloaded"
        parts.append(f"wait_until={wu}")

    # Story RECORDER-IDMAP — trailing comment with the command's
    # position-independent id. RF treats it as a regular line comment
    # (token starts with `#`); the FlowEditor parses it back out so
    # selector groups stay linked to their step even after
    # reorder / delete / insert in the visual editor. Skip when the
    # command has no candidates AND no id-bearing payload to map to —
    # the warning line above is its own comment.
    line = re.sub(r"[\r\n]+", " ", "    " + "    ".join(parts))
    if cmd.id and not (selector_needed and not cmd.selector_candidates):
        line += f"    # rbs:{cmd.id}"
    return line


def _opens_double_click(commands: list[RecordedCommand], i: int) -> bool:
    """The first click of a double click is recorded before anyone knows of the second."""
    if commands[i].keyword != "Click" or i + 1 >= len(commands):
        return False
    after = commands[i + 1]
    return (
        after.keyword == "Double Click"
        and after.frame_url == commands[i].frame_url
        and bool(after.selector_candidates)
        and after.selector_candidates[:1] == commands[i].selector_candidates[:1]
    )


DESKTOP_LIBRARY = "PlatynUI.BareMetal"


def _library_for_transport(transport: str) -> str:
    """Pick the Robot library import line for a given recording transport."""
    if transport in ("desktop_windows", "desktop_macos"):
        return DESKTOP_LIBRARY
    # web_playwright, chrome_extension, default → Browser library.
    return "Browser"


_APPLICATION = re.compile(r'\(?(/app:Application\[@Name="(?:[^"]|"")*"\])')

# Desktop steps that cannot run without an element. Typing can: it goes to
# whatever has the focus.
_DESKTOP_TARGETED_KEYWORDS = {"Pointer Click", "Pointer Multi Click", "Pointer Scroll"}


def _desktop_cell(value: Any, text: bool = False) -> str:
    """One cell that Robot Framework reads back as exactly `value`. `text`: free text the
    user typed, whose `name=` must not read as a named argument."""
    out = str(value).replace("\\", "\\\\")
    out = re.sub(r"([$@&%])(?=\{)", r"\\\1", out)
    out = out.replace("\n", "\\n").replace("\t", "\\t")
    if text:
        out = out.replace("=", "\\=")
    if out.startswith("#"):
        out = "\\" + out
    return re.sub(r"^ | $|(?<= ) ", "${SPACE}", out) or "${EMPTY}"


def _emit_desktop_command(cmd: RecordedCommand) -> str:
    """One step with the keywords of PlatynUI.BareMetal (and Process for the start).
    The selectors are complete XPath expressions already (`desktop_selector_synthesis`)."""
    if cmd.keyword == "Start Process":
        parts = [cmd.keyword, *(_desktop_cell(p) for p in cmd.args.get("program") or [])]
        return "    " + "    ".join(parts) + (f"    # rbs:{cmd.id}" if cmd.id else "")

    active = (
        cmd.selector_candidates[cmd.active_candidate_index] if cmd.selector_candidates else None
    )
    if active is None and cmd.keyword in _DESKTOP_TARGETED_KEYWORDS:
        # A pure comment, as in the web _emit_command: a call without its
        # element would click wherever the mouse happens to be.
        _logger.warning(
            "emit (desktop): targeted keyword %r has no selector "
            "candidate (cmd.id=%s, index=%d) — emitting as a "
            "comment so replay does not act on a wrong element",
            cmd.keyword,
            cmd.id or "<none>",
            cmd.index,
        )
        return (
            f"    # RBSCOPE: dropped {cmd.keyword} — no selector "
            f"captured (cmd.id={cmd.id or '<none>'})"
        )
    parts = [cmd.keyword]
    if active is None:
        parts.append("${None}")
    elif active.effective_override is not None and active.effective_override.strip():
        parts.append(active.effective_override)
    else:
        parts.append(_desktop_cell(active.value))
    for key, val in cmd.args.items():
        if key != "text":
            parts.append(f"{key}={_desktop_cell(val)}")
        elif re.fullmatch(r"%\{\w+\}", str(val)):
            parts.append(str(val))  # a recorded password: the variable that holds it
        else:
            parts.append(_desktop_cell(val, text=True))

    # RECORDER-IDMAP — the trailing `# rbs:<id>` links the step to its
    # sidecar candidates, as for web.
    line = "    " + "    ".join(parts)
    if cmd.id:
        line += f"    # rbs:{cmd.id}"
    return line


def _desktop_steps(commands: list[RecordedCommand]) -> list[str]:
    lines: list[str] = []
    raised = False  # PlatynUI has brought the application's window to the front
    for cmd in commands:
        if cmd.selector_candidates and not raised:
            app = _APPLICATION.match(cmd.selector_candidates[0].value)
            if cmd.args.get("activate") is False and app:
                # The first step is in a menu, which must not raise the window itself.
                lines.append(f"    Activate Window    ({_desktop_cell(app[1])}/Window)[1]")
            raised = True
        lines.append(_emit_desktop_command(cmd))
    return lines


def emit_robot(flow: RecordedFlow) -> str:
    """Serialise a RecordedFlow to `.robot` source.

    Web flows use Browser library syntax; desktop flows use PlatynUI's
    keywords and XPath. Selected by `flow.transport`.

    Output shape:

        *** Settings ***
        Library           Browser            # or PlatynUI.BareMetal

        *** Test Cases ***
        <name or fallback>
            <cmd 1>
            <cmd 2>
            ...
    """
    test_name = flow.name or f"Recording {flow.session_id}"
    # Robot test names cannot contain a line break; collapse.
    test_name = test_name.replace("\n", " ").strip() or f"Recording {flow.session_id}"

    library = _library_for_transport(flow.transport)
    is_desktop = library == DESKTOP_LIBRARY

    lines: list[str] = [
        "*** Settings ***",
        f"Library           {library}",
        "",
    ]
    starts = is_desktop and any(c.keyword == "Start Process" for c in flow.commands)
    if starts:
        lines.insert(2, "Library           Process")

    # Web flows reference `${HEADLESS}` in their bootstrap (`New Browser
    # chromium    headless=${HEADLESS}`) so the user can flip head /
    # headless without touching the test body. We MUST also DEFINE the
    # variable here, otherwise Robot Framework refuses to start with
    # "Variable '${HEADLESS}' not found." `false` is the right default
    # for recorded tests — they're authored by clicking through a real
    # page; running them headed by default is what the user expects.
    if not is_desktop:
        lines.extend(
            [
                "*** Variables ***",
                "${HEADLESS}       false",
                "",
            ]
        )

    lines.extend(
        [
            "*** Test Cases ***",
            test_name,
        ]
    )
    if starts:
        # Windows has no gentle end for it: without `kill` Robot Framework waits 30 seconds.
        lines.append("    [Teardown]    Terminate All Processes    kill=True")

    if not flow.commands:
        lines.append("    No Operation")
    elif is_desktop:
        lines.extend(_desktop_steps(flow.commands))
    else:
        # Web flows need an explicit Browser-library bootstrap before
        # any Click / Go To can run. We synthesise it from the FIRST
        # `Go To` we see (the captured initial-load) and drop that
        # original Go To since `New Page <url>` already navigates.
        first_goto_idx = next(
            (
                i
                for i, c in enumerate(flow.commands)
                if c.keyword == "Go To" and isinstance(c.args.get("url"), str)
            ),
            None,
        )
        initial_url = (
            flow.commands[first_goto_idx].args["url"]
            if first_goto_idx is not None
            else "about:blank"
        )
        lines.append("    New Browser    chromium    headless=${HEADLESS}")
        lines.append("    New Context")
        # Default `wait_until=load` waits for every ad/tracker subresource
        # to settle, which on real-world pages (heise.de etc.) routinely
        # exceeds the Browser-library 10s timeout even when the page is
        # visually loaded and interactive. `domcontentloaded` is enough
        # for any subsequent Click / Type Text to find its target.
        lines.append(
            f"    New Page    {_escape_page_token(initial_url)}    wait_until=domcontentloaded"
        )
        for i, cmd in enumerate(flow.commands):
            if i == first_goto_idx or _opens_double_click(flow.commands, i):
                continue
            lines.append(_emit_command(cmd))

    return "\n".join(lines) + "\n"
