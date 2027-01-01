"""Story W.5 — the right-click menu of the controlled Recorder browser.

A right click opens this menu instead of the browser's own. An entry adds a step
for the element under the mouse: a check, a wait, a keyword that has no gesture.
The page only sends the entry's id and what the user typed; `ACTIONS` holds the
keyword and its arguments, and `v2_payload_translator` builds the step from it.

The user's text is asked for inside the menu: Playwright closes `window.prompt`
at once, because nobody listens for dialogs.
"""

from __future__ import annotations

import json
from typing import Any

# Every keyword and argument here exists in Browser library (pinned by
# `test_context_menu_script.py`). `ask` is the argument the user types in the menu;
# `prefill`: the element's current text is the suggestion; `only`: a CSS selector the
# element must match.
CATALOG: dict[str, list[dict[str, Any]]] = {
    "Check": [
        {
            "id": "text_is",
            "label": "Text is …",
            "keyword": "Get Text",
            "args": {"operator": "=="},
            "ask": "expected",
            "prompt": "The text must be exactly:",
            "prefill": True,
        },
        {
            "id": "text_contains",
            "label": "Text contains …",
            "keyword": "Get Text",
            "args": {"operator": "*="},
            "ask": "expected",
            "prompt": "The text must contain:",
            "prefill": True,
        },
        {
            "id": "visible",
            "label": "Element is visible",
            "keyword": "Wait For Elements State",
            "args": {"state": "visible"},
        },
        {
            "id": "checked",
            "label": "Box is checked",
            "keyword": "Get Checkbox State",
            "args": {"operator": "==", "expected": "checked"},
            "only": "input[type=checkbox], input[type=radio]",
        },
        {
            "id": "unchecked",
            "label": "Box is not checked",
            "keyword": "Get Checkbox State",
            "args": {"operator": "==", "expected": "unchecked"},
            "only": "input[type=checkbox], input[type=radio]",
        },
    ],
    "Wait": [
        {
            "id": "gone",
            "label": "Until the element is gone",
            "keyword": "Wait For Elements State",
            "args": {"state": "hidden"},
        },
        {
            "id": "loaded",
            "label": "Until the page has loaded",
            "keyword": "Wait For Load State",
            "args": {"state": "networkidle"},
            "targeted": False,
        },
    ],
    "Do": [
        {"id": "hover", "label": "Move the mouse here", "keyword": "Hover", "args": {}},
        {
            "id": "scroll",
            "label": "Scroll to the element",
            "keyword": "Scroll To Element",
            "args": {},
        },
        {
            "id": "keys",
            "label": "Press a key …",
            "keyword": "Press Keys",
            "args": {},
            "ask": "keys",
            "prompt": "Key, for example Escape or Control+A:",
        },
        {
            "id": "screenshot",
            "label": "Take a screenshot of it",
            "keyword": "Take Screenshot",
            "args": {},
        },
    ],
}

ACTIONS: dict[str, dict[str, Any]] = {
    entry["id"]: {"targeted": True, **entry} for group in CATALOG.values() for entry in group
}

_FOR_THE_PAGE = {
    group: [
        {k: e[k] for k in ("id", "label", "ask", "prompt", "prefill", "only") if k in e}
        for e in entries
    ]
    for group, entries in CATALOG.items()
}

CONTEXT_MENU_SCRIPT: str = (
    r"""
(() => {
  if (window.__roboscopeContextMenuInstalled) return;
  window.__roboscopeContextMenuInstalled = true;

  const CATALOG = """
    + json.dumps(_FOR_THE_PAGE)
    + r""";

  // The shadow root is closed: the page's styles and scripts do not reach the menu.
  // The capture script ignores every event that comes through `host`.
  const host = document.createElement("div");
  host.style.cssText = "position: fixed; z-index: 2147483647; display: none";
  Object.defineProperty(window, "__roboscopeMenuHost", { value: host });
  const menu = document.createElement("div");
  menu.setAttribute("role", "menu");
  menu.setAttribute("aria-label", "RoboScope Recorder actions");
  host.attachShadow({ mode: "closed" }).appendChild(menu);
  const css = (el, text) => { el.style.cssText = text; return el; };
  css(menu, [
    "width: 250px", "max-height: calc(100vh - 16px)", "overflow: auto", "box-sizing: border-box",
    "background: white", "color: #1A2D50", "text-align: left",
    "border: 1px solid #ddd", "border-left: 4px solid #D4883E", "border-radius: 4px",
    "box-shadow: 0 4px 16px rgba(0,0,0,.2)", "padding: 4px 0",
    "font: 13px/1.4 -apple-system, Segoe UI, sans-serif",
  ].join("; "));

  // Keys typed in the menu are not for the page's shortcuts.
  for (const type of ["keydown", "keyup", "keypress", "input", "mousedown", "mouseup", "click"])
    host.addEventListener(type, (ev) => ev.stopPropagation());

  let element = null;  // snapshot of the element under the mouse when the menu opened

  const hide = () => { host.style.display = "none"; };

  function emit(entry, value) {
    hide();
    window.__roboscopeRecorder.send({ kind: "custom_action", action: entry.id, value, element });
  }

  function add(tag, text, style) {
    const el = css(document.createElement(tag), style);
    el.textContent = text;
    menu.appendChild(el);
    return el;
  }

  const PAD = "padding: 5px 14px; ";
  function ask(entry, current) {
    menu.textContent = "";
    const label = add("label", entry.prompt, "display: block; " + PAD);
    const input = css(document.createElement("input"),
      "display: block; width: 100%; box-sizing: border-box; margin: 4px 0; padding: 5px; font: inherit; border: 1px solid #2D63B0; border-radius: 3px");
    input.value = entry.prefill ? current : "";
    label.appendChild(input);
    const done = () => { if (input.value || entry.prefill) emit(entry, input.value); };
    const button = add("button", "Add step",
      "margin: 2px 14px 6px; padding: 5px 12px; font: inherit; cursor: pointer; color: white; background: #2D63B0; border: 0; border-radius: 3px");
    button.addEventListener("click", done);
    input.addEventListener("keydown", (ev) => { if (ev.key === "Enter" && !ev.isComposing) done(); });
    input.focus();
    input.select();
  }

  function build(target, current) {
    menu.textContent = "";
    for (const group of Object.keys(CATALOG)) {
      add("div", group, "padding: 6px 10px 2px; color: #666; font-size: 11px; text-transform: uppercase");
      for (const entry of CATALOG[group]) {
        if (entry.only && !target.matches(entry.only)) continue;
        const row = add("div", entry.label, PAD + "cursor: pointer");
        row.setAttribute("role", "menuitem");
        row.addEventListener("mouseenter", () => { row.style.background = "rgba(59, 125, 216, 0.12)"; });
        row.addEventListener("mouseleave", () => { row.style.background = "transparent"; });
        row.addEventListener("click", () => {
          if (entry.ask) ask(entry, current); else emit(entry);
        });
      }
    }
  }

  // What `Get Text` will read: the value of a field, else the visible text.
  function textOf(el) {
    if (window.__roboscopeRecorder.isSecret(el)) return "";
    if (el instanceof HTMLInputElement || el instanceof HTMLTextAreaElement) return el.value;
    return el.innerText || "";
  }

  document.addEventListener("contextmenu", (ev) => {
    ev.preventDefault();
    const target = window.__roboscopeRecorder.realTarget(ev);
    if (!(target instanceof Element) || target === host) return;
    element = window.__roboscopeRecorder.snapshot(target);
    build(target, textOf(target));
    document.documentElement.appendChild(host);
    host.style.display = "block";
    const box = menu.getBoundingClientRect();
    host.style.left = Math.max(8, Math.min(ev.clientX, window.innerWidth - box.width - 8)) + "px";
    host.style.top = Math.max(8, Math.min(ev.clientY, window.innerHeight - box.height - 8)) + "px";
  }, true);

  document.addEventListener("mousedown", (ev) => {
    if (!ev.composedPath().includes(host)) hide();
  }, true);

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") hide();
  }, true);
})();
"""
)
