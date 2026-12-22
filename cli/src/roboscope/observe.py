"""`roboscope observe`: the web observer.

Talks to the page only through `session.execute` and `session.probe` (behind the target
guard rail) with
Browser's `Evaluate JavaScript`:
1. one call reduces the page inside the browser to distinct interactive elements
   (identical snapshots collapsed with a count) and keeps the result in the page;
2. small calls fetch that result in pieces below the engine's string cap;
3. the recorder's selector synthesis proposes locators per element, one call per
   candidate counts its matches on the live page, and the recorder's verification
   ranks them. A locator is printed only if it matches exactly the observed
   element (or, for a collapsed group, exactly the group's elements).
"""

import argparse
import asyncio
import json
import os
import re
from pathlib import Path

from roboscope import database, masking, session
from roboscope.selector_synthesis import AncestorRef, ElementSnapshot, synthesise_selectors
from roboscope.selector_verification import MatchInfo, verify_candidates

BUDGET = 2400  # characters of the digest, about 600 tokens, whatever the page size
NAME_MAX = 40  # characters of an element name in the digest
_RF_SYNTAX = re.compile(r"[$@&%]\{|\\")  # variables and escapes Robot Framework resolves
# The identifying attributes a region's detail line shows.
DETAIL_ATTRIBUTES = {"id", "name", "type", "href", "placeholder", "title", "alt", "aria-label"} | {
    "class",
    "data-testid",
    "data-test-id",
    "data-qa",
    "data-test",
}

HELP = f"""\
Print a digest of the current web page in a session that has a Browser page open.
One line per distinct interactive element: role (or tag), name, and one locator that
matches exactly that element on the live page. Elements that no candidate locator
singles out say "no unique locator" instead of printing an ambiguous one. Identical
elements (table rows) appear once with a count, e.g. `button "Open" x200`, and a
locator that matches exactly those elements followed by `>> nth=<i>`: replace <i>
with 0 to count-1 to address one of them. Elements inside open shadow roots are
listed too; their locators may chain through the host, e.g. `#card >> button`.

With a REGION locator (a form, a table row, a component, or a single element), only
the elements inside it, and the element itself if interactive, are listed, each followed by a detail line: tag and identifying
attributes, live state (value, checked, disabled, readonly, required; never the
value of a password field) and up to two further verified locators after "also".
Locators are still verified against the whole page.

Budget: the digest never exceeds {BUDGET} characters (about {BUDGET // 4} tokens);
elements beyond it are counted on a final line. Every element, with its snapshot and
count, is in the full page artifact whose path the digest's last line names.
"""

# Same element snapshot shape as the recorder's capture script (capture_script.py):
# ancestors nearest first, crossing open shadow roots, shadow hosts flagged.
# Reductions: visible elements only, ancestors keep only the attributes synthesis reads,
# attribute values capped, identical snapshots collapsed. Output is ASCII-only JSON so
# that it can be sliced anywhere.
# The scripts travel as keyword arguments, so Robot Framework would resolve `${...}` and
# backslash escapes in them: they use neither (BS stands in for a backslash).
# Elements are collected below each root, inside open shadow roots too (the CSS query
# alone does not enter them). With `detail`, each snapshot also carries the element's
# live state; it is part of the snapshot, so elements in different states stay apart.
_COLLECT = r"""(roots, detail) => {
  const SEL = 'a[href],button,input:not([type=hidden]),select,textarea,summary,'
    + '[contenteditable=""],[contenteditable=true],' + ['button', 'link', 'checkbox', 'radio',
    'textbox', 'searchbox', 'combobox', 'listbox', 'option', 'menuitem', 'menuitemcheckbox',
    'menuitemradio', 'tab', 'switch', 'slider', 'spinbutton', 'treeitem']
    .map(r => '[role=' + r + ']').join(',');
  const KEEP = ['id', 'data-test-id', 'data-testid', 'data-qa', 'data-test'];
  const attrs = (e, keep) => {
    const o = {};
    for (const a of e.attributes) if (!keep || keep.includes(a.name)) o[a.name] = a.value.slice(0, 200);
    return o;
  };
  const up = e => {
    if (e.parentElement) return e.parentElement;
    const root = e.getRootNode && e.getRootNode();
    return root && root.host && root.host !== e ? root.host : null;
  };
  const visible = e => {
    const r = e.getBoundingClientRect(), s = getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
  };
  const BS = String.fromCharCode(92), char = String.fromCharCode;
  const truncate = s => { const t = String(s || '').trim(); return t.length > 60 ? t.slice(0, 59) + char(8230) : t; };
  const INPUT_ROLES = {checkbox: 'checkbox', radio: 'radio', range: 'slider', number: 'spinbutton',
    search: 'searchbox', submit: 'button', button: 'button', reset: 'button', image: 'button'};
  const roleOf = e => e.getAttribute('role') || {A: 'link', BUTTON: 'button', TEXTAREA: 'textbox',
    SUMMARY: 'button', SELECT: e.multiple || e.size > 1 ? 'listbox' : 'combobox',
    INPUT: INPUT_ROLES[e.type] || 'textbox'}[e.tagName] || null;
  const nameOf = e => [e.getAttribute('aria-label'), e.labels && e.labels[0] && e.labels[0].innerText,
    e.getAttribute('placeholder'), e.tagName === 'SELECT' ? null : e.innerText,
    e.getAttribute('title'), e.getAttribute('alt'),
    ['submit', 'button', 'reset'].includes(e.type) ? e.value : null]
    .find(v => v && v.trim())?.trim().replace(new RegExp(BS + 's+', 'g'), ' ') || null;
  const found = new Set();
  const take = e => { if (e.matches && e.matches(SEL)) found.add(e); if (e.shadowRoot) walk(e.shadowRoot); };
  const walk = root => { for (const e of root.querySelectorAll('*')) take(e); };
  for (const r of roots) { take(r); walk(r); }
  const stateOf = e => {
    const st = {}, type = (e.type || '').toLowerCase();
    if (type === 'checkbox' || type === 'radio') st.checked = e.checked;
    else if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.tagName) && type !== 'password'
      && !['submit', 'button', 'reset', 'image', 'file'].includes(type)) st.value = truncate(e.value);
    for (const k of ['disabled', 'readOnly', 'required']) if (e[k] === true) st[k.toLowerCase()] = true;
    return st;
  };
  const groups = new Map(), ids = new WeakMap();
  for (const el of found) {
    if (!visible(el)) continue;
    const ancestors = [];
    let shadow = false;
    for (let p = up(el), d = 0; p && d < 12; p = up(p), d++) {
      const host = !!p.shadowRoot;
      shadow = shadow || host;
      ancestors.push(Object.assign({tag: p.tagName.toLowerCase(), attributes: attrs(p, KEEP)},
        host ? {is_shadow_host: true} : {}));
    }
    const snap = {tag: el.tagName.toLowerCase(), attributes: attrs(el), text: truncate(el.textContent),
      aria_role: roleOf(el), aria_name: nameOf(el), ancestors,
      in_shadow_dom: shadow || el.getRootNode() instanceof ShadowRoot};
    if (detail) snap.state = stateOf(el);
    // ponytail: identical snapshots collapse; rows that carry a per-row id or testid
    // (or one on an ancestor) stay distinct and only the budget bounds them, though
    // observing one row as a region reaches any of them. Grouping by shape would need
    // its own locator pattern per group.
    const key = JSON.stringify(snap);
    let g = groups.get(key);
    if (!g) groups.set(key, g = {i: groups.size, item: Object.assign(snap, {n: 0})});
    g.item.n++;
    ids.set(el, g.i);
  }
  window.__roboscopeIds = ids;
  window.__roboscopePage = JSON.stringify([...groups.values()].map(g => g.item))
    .replace(new RegExp('[' + char(127) + '-' + char(65535) + ']', 'g'),
      c => BS + 'u' + c.charCodeAt(0).toString(16).padStart(4, '0'));
  return JSON.stringify({title: document.title.slice(0, 200), url: location.href.slice(0, 300),
    length: window.__roboscopePage.length, roots: roots.length});
}"""
_PAGE = "() => (" + _COLLECT + ")([document], false)"
_REGION = "(els) => (" + _COLLECT + ")(els, true)"  # with all_elements=True: every match

_PIECE = "(a) => { const [s, e] = a.split(':'); return window.__roboscopePage.slice(+s, +e); }"

# Match counts for one candidate, with the recorder's visibility rules
# (v2_recorder_task.py), plus how many matches are the observed item `a`.
_PROBE = r"""(els, a) => {
  const ids = window.__roboscopeIds;
  let visible = 0, actionable = 0, hits = 0;
  for (const el of els) {
    if (ids && ids.get(el) === +a) hits++;
    const style = getComputedStyle(el), rect = el.getBoundingClientRect();
    const inFlow = el.offsetParent !== null || style.position === 'fixed';
    if (inFlow && style.visibility !== 'hidden' && style.display !== 'none'
        && rect.width > 0 && rect.height > 0) {
      visible++;
      if (!(el.disabled === true || el.getAttribute('aria-disabled') === 'true')) actionable++;
    }
  }
  return JSON.stringify({total: els.length, visible, actionable, hits});
}"""


def register(commands):
    p = commands.add_parser(
        "observe",
        help="digest of the current web page with verified unique locators",
        description=HELP,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "region",
        nargs="?",
        help="locator of a region (a form, a table row, a component): list only the "
        "elements inside it, each with a second line of detail",
    )
    p.add_argument("--session", default="default", type=session.session_name)
    p.add_argument("--json", action="store_true", help="print JSON instead of text")
    p.add_argument(
        "--target",
        help="digest of this connected database target instead (tables and columns, "
        f"{database.SCHEMA_BUDGET} characters at most)",
    )
    p.set_defaults(func=session.run, command=_observe)


def _observe(args, engine):
    handle = session.live_handle(args.session, engine, root=Path(), env=os.environ)
    if args.target:
        return database.observe(engine, handle, args.target)
    return page(engine, handle, args.region)


def page(engine, handle, region=None):
    """Digest of the open web page in the session of `handle` (`session.live_handle`), or of
    the elements inside the locator `region`; `(data, text)`. The full page is written,
    masked with the session's secret values, to `<state>/observe/`."""

    def js(*arguments, probe=False):
        if probe:  # a synthesised candidate locator, matched on the open page
            r = session.probe(engine, handle, *arguments)
        else:
            r = session.execute(engine, handle, "Evaluate JavaScript", list(arguments))
        if r["status"] != "PASS":
            raise session.Refused(f"cannot observe the page: {r['error'][:300]}")
        if r["length"] != len(r["output"]):
            raise engine.EngineError(f"the engine shortened a {r['length']}-character result")
        return r["output"]

    if region:
        page = json.loads(js(region, _REGION, "all_elements=True"))
        if not page["roots"]:
            raise session.Refused(f"region {region} matches no element on the page")
    else:
        page = json.loads(js("${None}", _PAGE))
    chunk = engine.STRING_CAP - 100  # room for the engine's own wrapping
    pieces = range(0, page["length"], chunk)
    items = json.loads("".join(js("${None}", _PIECE, f"arg={i}:{i + chunk}") for i in pieces))

    scope = "region" if region else "page"
    named = f"  region {_short(region, 120)}" if region else ""
    artifact = handle["state"] / "observe" / ("region" if region else "")
    artifact /= f"{handle['session']}.json"
    header = (
        f'page "{_short(page["title"], 60)}"  {_short(page["url"], 120)}{named}  '
        f"{sum(i['n'] for i in items)} elements, {len(items)} distinct"
    )
    footer = f"full {scope}: {artifact.as_posix()}"
    lines, shown = [header], []
    used = len(header) + len(footer) + 80  # room for the "more" line
    for index, item in enumerate(items):
        found = _locators(item, index, js)
        item["locator"] = found[0] if found else None
        line = _line(item)
        if region:
            item["also"] = found[1:3]
            line += "\n" + _detail(item)
        if used + len(line) + 1 > BUDGET:
            item.pop("locator")
            item.pop("also", None)
            break
        used += len(line) + 1
        lines.append(line)
        shown.append(item)
    more = len(items) - len(shown)
    if more:
        lines.append(f"... {more} more distinct elements, see the full {scope}")
    lines.append(footer)

    artifact.parent.mkdir(parents=True, exist_ok=True)
    (handle["state"] / ".gitignore").write_text("*\n")  # all of .roboscope/
    full = json.dumps({**page, "items": items}, indent=1)
    artifact.write_text(masking.mask_values(full, handle["secret_values"]), encoding="utf-8")
    data = {
        "page": {"title": page["title"], "url": page["url"], "distinct": len(items)},
        "elements": [
            {
                "role": i["aria_role"] or i["tag"],
                "name": i["aria_name"],
                "count": i["n"],
                "locator": i["locator"],
                **({"detail": _detail_data(i)} if region else {}),
            }
            for i in shown
        ],
        "more": more,
        "artifact": artifact.as_posix(),
    }
    return data, "\n".join(lines)


def _locators(item, index, js):
    """Verified locators matching exactly this item's elements, best first."""
    snap = ElementSnapshot(
        tag=item["tag"],
        attributes=item["attributes"],
        text=item["text"],
        aria_role=item["aria_role"],
        aria_name=item["aria_name"],
        ancestors=[
            AncestorRef(a["tag"], a["attributes"], is_shadow_host=a.get("is_shadow_host", False))
            for a in item["ancestors"]
        ],
        in_shadow_dom=item["in_shadow_dom"],
    )
    candidates = synthesise_selectors(snap)
    # ponytail: the copied synthesis (`_shadow_chain`) chains a shadow element through its
    # host with an inner `[aria-label=...]` that misses fields named by their label, so the
    # testid, role and text candidates are chained through that host here as well. This
    # leans on the copy's `host >> inner` css format and strategy names; move it into
    # `_shadow_chain` once the backend imports synthesis from this package (ADR-0004).
    hosts = [
        c.value.split(" >> ")[0]
        for c in candidates
        if item["in_shadow_dom"] and c.strategy == "css" and " >> " in c.value
    ]
    candidates += [
        c.model_copy(update={"value": f"{h} >> {c.value}", "quality_score": c.quality_score - 1})
        for h in hosts
        for c in candidates
        if c.strategy in ("testid", "aria", "text")
    ]
    infos = {}
    for c in candidates:
        if _RF_SYNTAX.search(c.value):
            # Robot Framework would resolve this before Browser sees it, so the locator
            # verified would not be the one printed: unverifiable.
            infos[c.value] = None
            continue
        try:
            m = json.loads(js(c.value, _PROBE, "all_elements=True", f"arg={index}", probe=True))
        except session.Refused:  # e.g. a candidate the engine cannot parse: unverifiable
            if js("${None}", "() => String(!!window.__roboscopeIds)") != "true":
                raise session.Refused("the page changed while it was observed") from None
            infos[c.value] = None
            continue
        exact = m["total"] == m["hits"] == item["n"]
        # Anything but exactly the observed elements counts as no match, so the
        # verifier never turns an ambiguous candidate into a `>> nth=0` guess.
        infos[c.value] = (
            MatchInfo(1, int(m["visible"] > 0), int(m["actionable"] > 0))
            if exact
            else MatchInfo(0, 0, 0)
        )

    async def lookup(c):
        return infos[c.value]

    ranked = asyncio.run(verify_candidates(candidates, lookup))
    return [c.value for c in ranked if c.verified_unique]


def _detail_data(item):
    attributes = {k: v for k, v in item["attributes"].items() if k in DETAIL_ATTRIBUTES}
    return {"tag": item["tag"], "attributes": attributes} | {k: item[k] for k in ("state", "also")}


def _detail(item):
    d = _detail_data(item)
    parts = [" ".join([d["tag"]] + [f'{k}="{_short(v, 40)}"' for k, v in d["attributes"].items()])]
    state = []
    for k, v in d["state"].items():
        if k == "value":
            state.append(f'value="{_short(v, 40)}"')
        elif k == "checked":
            state.append("checked" if v else "unchecked")
        else:
            state.append(k)
    if state:
        parts.append(" ".join(state))
    if d["also"]:
        parts.append("also " + ", ".join(d["also"]))
    return "  " + "  ".join(parts)


def _line(item):
    head = item["aria_role"] or item["tag"]
    if item["aria_name"]:
        head += f' "{_short(item["aria_name"], NAME_MAX)}"'
    if item["n"] > 1:
        head += f" x{item['n']}"
    if item["locator"] is None:
        return f"{head}  no unique locator"
    return f"{head}  {item['locator']}" + (" >> nth=<i>" if item["n"] > 1 else "")


def _short(text, limit):
    return text if len(text) <= limit else text[: limit - 3] + "..."
