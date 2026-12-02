/* global module */
/**
 * RoboScope browser sessions: the executor in the attached tab
 * (docs/browser-session-protocol.md, ADR-0009).
 *
 * The service worker (browser-session.js) injects this file into the top frame of
 * the one attached tab and calls `__roboscopeSession.run(command)` with the
 * command as data. Everything it does is a fixed function of this file: it never
 * evaluates code from the server. `Go To` and `Take Screenshot` run in the
 * service worker; every other keyword of the protocol runs here.
 *
 * The same file defines `addressAllowed`, which the service worker and the side
 * panel import, so that every check of an address is this one.
 */
(function () {
  if (globalThis.__roboscopeSession) return;

  const WAIT = 10000; // how long an action waits for its element, as the Browser library
  const POLL = 50;

  // --- addresses (targets.py: allowed_host_ports, address_allowed) ---------------------

  const DEFAULT_PORTS = { 'http:': 80, 'https:': 443, 'ws:': 80, 'wss:': 443 };

  /** [host, port] of an address as a browser reads it; port null when left open. */
  function hostPort(address) {
    let a = String(address).replace(/\\/g, '/').replace(/^((?:https?|wss?):)\/*/i, '$1//');
    const scheme = a.includes('://');
    if (!scheme) a = `x://${a}`; // a scheme without a default port: the port stays as written
    const u = new URL(a);
    const port = u.port ? Number(u.port) : (scheme && DEFAULT_PORTS[u.protocol]) || null;
    return [u.hostname.replace(/^\[|\]$/g, '').toLowerCase(), port];
  }

  /** Whether `address` (a tab's URL) is within `addresses` (a target's entries). */
  function addressAllowed(address, addresses) {
    if (!address || !Array.isArray(addresses)) return false;
    let host;
    let port;
    try {
      [host, port] = hostPort(address);
    } catch (_) {
      return false;
    }
    if (!host) return false;
    return addresses.some((entry) => {
      if (typeof entry !== 'string' || entry.toLowerCase().startsWith('file:')) return false;
      let h;
      let p;
      try {
        [h, p] = hostPort(entry);
      } catch (_) {
        return false;
      }
      // `*` stays within one label of a host name
      const pattern = new RegExp(`^${h.replace(/[.+?^${}()|[\]\\]/g, '\\$&').replace(/\*/g, '[^.]*')}$`);
      return pattern.test(host) && (p === null || port === null || p === port);
    });
  }

  // --- the page ------------------------------------------------------------------------

  const win = () => globalThis.window;
  const doc = () => win().document;
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const norm = (s) => String(s || '').replace(/\s+/g, ' ').trim();
  const innerText = (e) => (e.innerText === undefined ? e.textContent : e.innerText);

  /** Every element below `root`, inside open shadow roots too. */
  function* all(root) {
    for (const e of root.querySelectorAll('*')) {
      yield e;
      if (e.shadowRoot) yield* all(e.shadowRoot);
    }
  }

  // The observer's element roles and names (cli/src/roboscope/observe.py, _COLLECT).
  const INPUT_ROLES = {
    checkbox: 'checkbox', radio: 'radio', range: 'slider', number: 'spinbutton',
    search: 'searchbox', submit: 'button', button: 'button', reset: 'button', image: 'button',
  };
  const roleOf = (e) => e.getAttribute('role') || {
    A: 'link', BUTTON: 'button', TEXTAREA: 'textbox', SUMMARY: 'button',
    SELECT: e.multiple || e.size > 1 ? 'listbox' : 'combobox',
    INPUT: INPUT_ROLES[e.type] || 'textbox',
  }[e.tagName] || null;
  const nameOf = (e) => [e.getAttribute('aria-label'), e.labels && e.labels[0] && innerText(e.labels[0]),
    e.getAttribute('placeholder'), e.tagName === 'SELECT' ? null : innerText(e),
    e.getAttribute('title'), e.getAttribute('alt'),
    ['submit', 'button', 'reset'].includes(e.type) ? e.value : null]
    .find((v) => v && v.trim())?.trim().replace(/\s+/g, ' ') || null;

  // --- selectors -----------------------------------------------------------------------

  class SelectorError extends Error {}
  const ATTRIBUTE_ENGINES = ['id', 'data-testid', 'data-test-id', 'data-qa', 'data-test'];

  /** `selector` split at ` >> ` outside quotes and brackets. */
  function chain(selector) {
    const parts = [];
    let quote = null;
    let depth = 0;
    let start = 0;
    for (let i = 0; i < selector.length; i++) {
      const c = selector[i];
      if (quote) {
        if (c === '\\') i++;
        else if (c === quote) quote = null;
      } else if (c === '"' || c === "'") quote = c;
      else if (c === '[' || c === '(') depth++;
      else if (c === ']' || c === ')') depth--;
      else if (depth === 0 && selector.startsWith('>>', i)) {
        if (selector[i + 2] === '>') {
          throw new SelectorError(`Frames (>>>) are not supported in a browser session: ${selector}`);
        }
        parts.push(selector.slice(start, i));
        start = i + 2;
        i++;
      }
    }
    parts.push(selector.slice(start));
    return parts.map((p) => p.trim()).map((p) => {
      if (!p) throw new SelectorError(`Invalid selector: ${selector}`);
      return part(p);
    });
  }

  function part(p) {
    const nth = /^nth=(-?\d+)$/.exec(p);
    if (nth) return { engine: 'nth', body: Number(nth[1]) };
    const named = /^([a-z][a-z0-9:_-]*)=([\s\S]*)$/i.exec(p);
    if (named) {
      const engine = named[1].toLowerCase();
      if (['css', 'xpath', 'text', 'role', ...ATTRIBUTE_ENGINES].includes(engine)) {
        return { engine, body: named[2] };
      }
      throw new SelectorError(`The selector engine "${named[1]}" is not supported in a browser session`);
    }
    if (p.startsWith('//') || p.startsWith('..')) return { engine: 'xpath', body: p };
    if (p.startsWith('"') || p.startsWith("'")) return { engine: 'text', body: p };
    return { engine: 'css', body: p };
  }

  function unquote(body) {
    const m = /^(["'])([\s\S]*)\1$/.exec(body.trim());
    return m ? m[2].replace(/\\(.)/g, '$1') : null;
  }

  function query({ engine, body }, scope) {
    if (engine === 'css') {
      const roots = [scope, ...(scope.shadowRoot ? [scope.shadowRoot] : [])];
      for (const e of all(scope)) if (e.shadowRoot) roots.push(e.shadowRoot);
      try {
        return roots.flatMap((r) => [...r.querySelectorAll(body)]);
      } catch (_) {
        throw new SelectorError(`Invalid selector: ${body}`);
      }
    }
    if (engine === 'xpath') {
      const expr = scope.nodeType !== 9 && body.startsWith('/') ? `.${body}` : body;
      let snap;
      try {
        snap = doc().evaluate(expr, scope, null, win().XPathResult.ORDERED_NODE_SNAPSHOT_TYPE, null);
      } catch (_) {
        throw new SelectorError(`Invalid xpath: ${body}`);
      }
      const out = [];
      for (let i = 0; i < snap.snapshotLength; i++) {
        if (snap.snapshotItem(i).nodeType === 1) out.push(snap.snapshotItem(i));
      }
      return out;
    }
    if (engine === 'text') {
      const exact = unquote(body);
      const want = norm(exact === null ? body : exact);
      const textOf = (e) => norm(['submit', 'button', 'reset'].includes(e.type) && e.tagName === 'INPUT'
        ? e.value : e.textContent);
      const hit = (e) => !['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'HEAD', 'TITLE'].includes(e.tagName)
        && (exact === null ? textOf(e).toLowerCase().includes(want.toLowerCase()) : textOf(e) === want);
      const found = [...all(scope)].filter(hit);
      return found.filter((e) => !found.some((o) => o !== e && e.contains(o))); // the innermost
    }
    if (engine === 'role') {
      const m = /^([a-z]+)\s*(?:\[\s*name\s*=\s*("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*')\s*\])?$/i.exec(body.trim());
      if (!m) throw new SelectorError(`Unsupported role selector (role=<role>[name="<name>"] only): role=${body}`);
      const name = m[2] ? unquote(m[2]) : null;
      return [...all(scope)].filter((e) => roleOf(e) === m[1].toLowerCase() && shown(e)
        && (name === null || nameOf(e) === norm(name)));
    }
    // id=, data-testid= and the like
    const value = unquote(body) ?? body;
    return [...all(scope)].filter((e) => e.getAttribute(engine) === value);
  }

  /** The elements `selector` matches, in the Browser library's selector syntax. */
  function resolve(selector) {
    let scopes = [doc()];
    for (const p of chain(String(selector))) {
      if (p.engine === 'nth') {
        const e = scopes.at(p.body);
        scopes = e ? [e] : [];
      } else {
        scopes = [...new Set(scopes.flatMap((s) => query(p, s)))];
      }
    }
    return scopes;
  }

  // --- element states ------------------------------------------------------------------

  const shown = (e) => (e.checkVisibility ? e.checkVisibility({ visibilityProperty: true }) : true)
    && !e.closest('[aria-hidden="true"]');
  function visible(e) {
    const r = e.getBoundingClientRect();
    const s = win().getComputedStyle(e);
    return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none';
  }
  const enabled = (e) => !(e.disabled === true || (e.matches && e.matches(':disabled'))
    || e.getAttribute('aria-disabled') === 'true');
  const NOT_TYPED = ['checkbox', 'radio', 'file', 'submit', 'button', 'reset', 'image', 'range', 'color', 'hidden'];
  const contentEditable = (e) => {
    const c = e.closest('[contenteditable]');
    return !!c && c.getAttribute('contenteditable') !== 'false';
  };
  const fillable = (e) => (e.tagName === 'INPUT' && !NOT_TYPED.includes((e.type || '').toLowerCase()))
    || e.tagName === 'TEXTAREA' || contentEditable(e);
  const editable = (e) => enabled(e) && !e.readOnly && (fillable(e) || e.tagName === 'SELECT');
  const checked = (e) => e.checked === true || e.getAttribute('aria-checked') === 'true';
  function focused() {
    let a = doc().activeElement;
    while (a && a.shadowRoot && a.shadowRoot.activeElement) a = a.shadowRoot.activeElement;
    return a;
  }

  const CHECKS = { visible, enabled, editable };

  /** The one element `selector` matches once it passes `checks`, waiting up to `wait` ms. */
  async function element(selector, checks, wait) {
    const end = Date.now() + wait;
    for (;;) {
      const found = resolve(selector);
      if (found.length > 1) {
        throw new Error(`strict mode violation: ${selector} resolved to ${found.length} elements`);
      }
      const failing = found.length ? checks.find((c) => !CHECKS[c](found[0])) : null;
      if (found.length && !failing) return found[0];
      if (Date.now() >= end) {
        throw new Error(found.length
          ? `Element ${selector} is not ${failing} after ${wait} ms`
          : `Element not found: ${selector}`);
      }
      await sleep(POLL);
    }
  }

  // --- input -----------------------------------------------------------------------------

  function fire(e, type, init = {}, Kind = win().Event) {
    return e.dispatchEvent(new Kind(type, { bubbles: true, cancelable: true, composed: true, ...init }));
  }

  function mouse(e, types, init = {}) {
    const r = e.getBoundingClientRect();
    const at = { view: win(), clientX: r.left + r.width / 2, clientY: r.top + r.height / 2, ...init };
    let go = true;
    for (const type of types) {
      const Kind = type.startsWith('pointer') ? (win().PointerEvent || win().MouseEvent) : win().MouseEvent;
      const bubbles = !type.endsWith('enter');
      go = fire(e, type, { ...at, bubbles }, Kind) && go;
      if (type === 'mousedown' && go && typeof e.focus === 'function') e.focus();
    }
  }

  const BUTTONS = { left: 0, middle: 1, right: 2 };

  function click(e, button = 'left') {
    e.scrollIntoView?.({ block: 'center', inline: 'center' });
    const b = BUTTONS[button];
    const init = { button: b, buttons: 1 << b, detail: 1 };
    mouse(e, ['pointerover', 'mouseover', 'pointerdown', 'mousedown', 'pointerup', 'mouseup'], init);
    mouse(e, [b === 0 ? 'click' : b === 1 ? 'auxclick' : 'contextmenu'], { ...init, buttons: 0 });
  }

  function setValue(e, value) {
    if (e.tagName === 'INPUT' || e.tagName === 'TEXTAREA') {
      // the prototype's setter: frameworks that track the value see the change
      const proto = e.tagName === 'INPUT' ? win().HTMLInputElement.prototype : win().HTMLTextAreaElement.prototype;
      Object.getOwnPropertyDescriptor(proto, 'value').set.call(e, value);
    } else {
      e.textContent = value;
    }
  }
  const valueOf = (e) => (e.tagName === 'INPUT' || e.tagName === 'TEXTAREA' ? e.value : e.textContent);
  const input = (e, data, inputType = 'insertText') =>
    fire(e, 'input', { data, inputType, cancelable: false }, win().InputEvent || win().Event);

  const MODIFIERS = { Control: 'ctrlKey', Shift: 'shiftKey', Alt: 'altKey', Meta: 'metaKey' };
  const codeOf = (key) => (/^[a-z]$/i.test(key) ? `Key${key.toUpperCase()}` : /^\d$/.test(key) ? `Digit${key}` : key);
  const keyEvent = (e, type, key, flags) =>
    fire(e, type, { key, code: codeOf(key), ...flags }, win().KeyboardEvent);

  /** One key or combination (`Control+a`), as a real keyboard would send it to `e`. */
  function press(e, combo) {
    const parts = combo === '+' ? ['+'] : combo.split('+').map((k, i, a) => (k === '' && i === a.length - 1 ? '+' : k))
      .filter((k) => k !== '');
    const key = parts.pop();
    const mods = parts.map((m) => (m === 'ControlOrMeta' ? 'Control' : m));
    const flags = Object.fromEntries(mods.filter((m) => MODIFIERS[m]).map((m) => [MODIFIERS[m], true]));
    mods.forEach((m) => keyEvent(e, 'keydown', m, flags));
    const go = keyEvent(e, 'keydown', key, flags);
    const plain = !flags.ctrlKey && !flags.altKey && !flags.metaKey;
    if (go && plain) {
      if (key.length === 1) {
        keyEvent(e, 'keypress', key, flags);
        if (fillable(e)) {
          setValue(e, valueOf(e) + key);
          input(e, key);
        }
      } else if (key === 'Enter' && e.tagName === 'TEXTAREA') {
        setValue(e, `${e.value}\n`);
        input(e, null, 'insertLineBreak');
      } else if (key === 'Enter' && e.form && e.tagName === 'INPUT') {
        e.form.requestSubmit ? e.form.requestSubmit() : e.form.submit(); // implicit submission
      } else if (key === 'Backspace' && fillable(e)) {
        setValue(e, valueOf(e).slice(0, -1));
        input(e, null, 'deleteContentBackward');
      }
    }
    keyEvent(e, 'keyup', key, flags);
    mods.reverse().forEach((m) => keyEvent(e, 'keyup', m, {}));
  }

  // --- the observation (observe.py, _COLLECT) -----------------------------------------------

  const SEL = 'a[href],button,input:not([type=hidden]),select,textarea,summary,'
    + '[contenteditable=""],[contenteditable=true],' + ['button', 'link', 'checkbox', 'radio',
    'textbox', 'searchbox', 'combobox', 'listbox', 'option', 'menuitem', 'menuitemcheckbox',
    'menuitemradio', 'tab', 'switch', 'slider', 'spinbutton', 'treeitem']
    .map((r) => `[role=${r}]`).join(',');
  const KEEP = ['id', 'data-test-id', 'data-testid', 'data-qa', 'data-test'];

  let observed = null; // { url, ids }: element -> item index of the last observation, on this page

  function observe(region) {
    const roots = region ? resolve(region) : [doc()];
    const attrs = (e, keep) => {
      const o = {};
      for (const a of e.attributes) if (!keep || keep.includes(a.name)) o[a.name] = a.value.slice(0, 200);
      if (!keep && (e.type || '').toLowerCase() === 'password') delete o.value; // never a password
      return o;
    };
    const up = (e) => {
      if (e.parentElement) return e.parentElement;
      const root = e.getRootNode && e.getRootNode();
      return root && root.host && root.host !== e ? root.host : null;
    };
    const truncate = (s) => {
      const t = String(s || '').trim();
      return t.length > 60 ? `${t.slice(0, 59)}…` : t;
    };
    const found = new Set();
    const take = (e) => {
      if (e.matches && e.matches(SEL)) found.add(e);
      if (e.shadowRoot) walk(e.shadowRoot);
    };
    const walk = (root) => {
      for (const e of root.querySelectorAll('*')) take(e);
    };
    for (const r of roots) {
      take(r);
      walk(r);
    }
    const stateOf = (e) => {
      const st = {};
      const type = (e.type || '').toLowerCase();
      if (type === 'checkbox' || type === 'radio') st.checked = e.checked;
      else if (['INPUT', 'TEXTAREA', 'SELECT'].includes(e.tagName) && type !== 'password'
        && !['submit', 'button', 'reset', 'image', 'file'].includes(type)) st.value = truncate(e.value);
      for (const k of ['disabled', 'readOnly', 'required']) if (e[k] === true) st[k.toLowerCase()] = true;
      return st;
    };
    const groups = new Map();
    const ids = new WeakMap();
    for (const el of found) {
      if (!visible(el)) continue;
      const ancestors = [];
      let shadow = false;
      for (let p = up(el), d = 0; p && d < 12; p = up(p), d++) {
        const host = !!p.shadowRoot;
        shadow = shadow || host;
        ancestors.push({
          tag: p.tagName.toLowerCase(), attributes: attrs(p, KEEP), ...(host ? { is_shadow_host: true } : {}),
        });
      }
      const snap = {
        tag: el.tagName.toLowerCase(), attributes: attrs(el), text: truncate(el.textContent),
        aria_role: roleOf(el), aria_name: nameOf(el), ancestors,
        in_shadow_dom: shadow || el.getRootNode() instanceof win().ShadowRoot,
      };
      if (region) snap.state = stateOf(el);
      const key = JSON.stringify(snap);
      let g = groups.get(key);
      if (!g) groups.set(key, g = { i: groups.size, item: Object.assign(snap, { n: 0 }) });
      g.item.n++;
      ids.set(el, g.i);
    }
    observed = { url: win().location.href, ids };
    return JSON.stringify({
      title: doc().title.slice(0, 200), url: win().location.href.slice(0, 300),
      roots: roots.length, items: [...groups.values()].map((g) => g.item),
    });
  }

  /** How many elements `selector` matches, visible, actionable, and of item `item`. */
  function count(selector, item) {
    if (!observed || observed.url !== win().location.href) {
      throw new Error('Nothing was observed on this page: send Observe Page first.');
    }
    let visibleN = 0;
    let actionable = 0;
    let hits = 0;
    const els = resolve(selector);
    for (const el of els) {
      if (observed.ids.get(el) === Number(item)) hits++;
      const style = win().getComputedStyle(el);
      const rect = el.getBoundingClientRect();
      const inFlow = el.offsetParent !== null || style.position === 'fixed';
      if (inFlow && style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0) {
        visibleN++;
        if (!(el.disabled === true || el.getAttribute('aria-disabled') === 'true')) actionable++;
      }
    }
    return JSON.stringify({ total: els.length, visible: visibleN, actionable, hits });
  }

  // --- Wait For Elements State ---------------------------------------------------------------

  const STATES = {
    attached: () => true,
    visible,
    enabled,
    disabled: (e) => !enabled(e),
    editable,
    readonly: (e) => !editable(e),
    selected: (e) => e.selected === true || e.getAttribute('aria-selected') === 'true',
    deselected: (e) => !STATES.selected(e),
    focused: (e) => focused() === e,
    defocused: (e) => focused() !== e,
    checked,
    unchecked: (e) => !checked(e),
  };

  async function waitForState(selector, state, timeout) {
    const end = Date.now() + timeout;
    let rect = null;
    for (;;) {
      const found = resolve(selector);
      let ok;
      if (state === 'detached') ok = found.length === 0;
      else if (found.length > 1) {
        throw new Error(`strict mode violation: ${selector} resolved to ${found.length} elements`);
      } else if (state === 'hidden') ok = found.length === 0 || !visible(found[0]);
      else if (!found.length) ok = false;
      else if (state === 'stable') {
        const r = found[0].getBoundingClientRect();
        const now = [r.x, r.y, r.width, r.height].join();
        ok = visible(found[0]) && now === rect;
        rect = now;
      } else if (STATES[state]) ok = STATES[state](found[0]);
      else throw new Error(`Unknown state: ${state}`);
      if (ok) return;
      if (Date.now() >= end) throw new Error(`Timeout ${timeout} ms exceeded waiting for ${selector} to be ${state}`);
      await sleep(POLL);
    }
  }

  // --- the keywords ------------------------------------------------------------------------

  const ACTION = ['visible', 'enabled'];
  const notFillable = (s) => new Error(`Element ${s} is not an <input>, <textarea> or [contenteditable] element`);
  const KEYWORDS = {
    async 'Click'(a, wait) {
      click(await element(a.selector, ACTION, wait), a.button || 'left');
    },
    async 'Fill Text'(a, wait) {
      const e = await element(a.selector, a.force ? [] : [...ACTION, 'editable'], wait);
      if (!fillable(e)) throw notFillable(a.selector);
      e.focus?.();
      setValue(e, String(a.txt));
      input(e, String(a.txt));
      fire(e, 'change');
    },
    async 'Type Text'(a, wait) {
      const e = await element(a.selector, [...ACTION, 'editable'], wait);
      if (!fillable(e)) throw notFillable(a.selector);
      e.focus?.();
      if (a.clear !== false) {
        setValue(e, '');
        input(e, null, 'deleteContentBackward');
      }
      for (const ch of String(a.txt)) {
        const flags = {};
        if (keyEvent(e, 'keydown', ch, flags)) {
          keyEvent(e, 'keypress', ch, flags);
          setValue(e, valueOf(e) + ch);
          input(e, ch);
        }
        keyEvent(e, 'keyup', ch, flags);
        if (a.delay) await sleep(a.delay);
      }
    },
    async 'Press Keys'(a, wait) {
      const e = await element(a.selector, ['visible'], wait);
      e.focus?.();
      for (const key of a.keys || []) press(e, String(key));
    },
    async 'Select Options By'(a, wait) {
      const e = await element(a.selector, ACTION, wait);
      if (e.tagName !== 'SELECT') throw new Error(`Element ${a.selector} is not a <select> element`);
      const options = [...e.options];
      const by = {
        value: (o) => o.value, label: (o) => o.label, text: (o) => o.text, index: (o) => String(o.index),
      }[a.attribute];
      if (!by) throw new Error(`Select Options By takes value, label, text or index, not ${a.attribute}`);
      const picked = (a.values || []).map((v) => {
        const o = options.find((x) => by(x) === String(v));
        if (!o) throw new Error(`Option not found in ${a.selector}: ${a.attribute}=${v}`);
        return o;
      });
      if (!e.multiple && picked.length > 1) throw new Error(`${a.selector} is not a multiple select`);
      options.forEach((o) => {
        o.selected = picked.includes(o);
      });
      input(e, null);
      fire(e, 'change');
    },
    async 'Check Checkbox'(a, wait) {
      const e = await element(a.selector, a.force ? [] : ACTION, wait);
      const box = (e.tagName === 'INPUT' && ['checkbox', 'radio'].includes(e.type))
        || ['checkbox', 'radio', 'switch', 'menuitemcheckbox'].includes(e.getAttribute('role'));
      if (!box) throw new Error(`Element ${a.selector} is not a checkbox or radio button`);
      if (checked(e)) return;
      click(e);
      if (!checked(e)) throw new Error(`Clicking ${a.selector} did not check it`);
    },
    async 'Hover'(a, wait) {
      const e = await element(a.selector, ['visible'], wait);
      e.scrollIntoView?.({ block: 'center', inline: 'center' });
      mouse(e, ['pointerover', 'pointerenter', 'mouseover', 'mouseenter', 'pointermove', 'mousemove']);
    },
    async 'Get Text'(a, wait) {
      const e = await element(a.selector, [], wait);
      return ['INPUT', 'TEXTAREA'].includes(e.tagName) ? e.value : innerText(e);
    },
    async 'Get Attribute'(a, wait) {
      const e = await element(a.selector, [], wait);
      const value = e.getAttribute(a.attribute);
      if (value === null) throw new Error(`Attribute '${a.attribute}' not found in ${a.selector}`);
      return value;
    },
    async 'Wait For Elements State'(a) {
      await waitForState(a.selector, a.state || 'visible', Number(a.timeout ?? WAIT));
    },
    async 'Observe Page'(a) {
      return observe(a.region);
    },
    async 'Count Matches'(a) {
      return count(a.selector, a.item);
    },
  };

  /** Execute one command of the protocol on this page; its result without `url`.
   *  `wait` (ms) is how long an action waits for its element. */
  async function run(command, { wait = WAIT } = {}) {
    const { keyword, args = {}, allowed } = command || {};
    try {
      // The second line of defence: the service worker checked the tab's address too.
      if (!addressAllowed(win().location.href, allowed)) throw new Error('tab outside the target');
      if (!Object.hasOwn(KEYWORDS, keyword)) throw new Error(`Unknown keyword: ${keyword}`);
      const out = await KEYWORDS[keyword](args, wait);
      return { status: 'PASS', output: out === undefined || out === null ? null : String(out), error: null };
    } catch (e) {
      return { status: 'FAIL', output: null, error: String(e && e.message ? e.message : e).slice(0, 10000) };
    }
  }

  // --- the mark of the attached tab ---------------------------------------------------------

  const MARK = 'roboscope-attached';

  /** Mark the page as attached: a frame around the window and a label, drawn by the
   *  extension in a closed shadow root that takes no clicks. */
  function mark(label) {
    if (doc().querySelector(MARK)) return;
    const host = doc().createElement(MARK);
    host.setAttribute('style', 'all: initial; position: fixed; inset: 0; pointer-events: none; z-index: 2147483647;');
    const root = host.attachShadow({ mode: 'closed' });
    const frame = doc().createElement('div');
    frame.setAttribute('style', 'position: fixed; inset: 0; border: 4px solid #D4883E; pointer-events: none;'
      + 'box-sizing: border-box;');
    const tag = doc().createElement('div');
    tag.textContent = label;
    tag.setAttribute('style', 'position: fixed; right: 8px; bottom: 8px; padding: 4px 10px; pointer-events: none;'
      + 'background: #1A2D50; color: #fff; font: 600 12px/1.4 system-ui, sans-serif; border-radius: 4px;'
      + 'border: 2px solid #D4883E; opacity: 0.92;');
    root.append(frame, tag);
    doc().documentElement.append(host);
  }

  function unmark() {
    doc().querySelectorAll(MARK).forEach((e) => e.remove());
  }

  // `doc`: this document's id, so the service worker sees when a new document replaced it
  const api = { run, addressAllowed, mark, unmark, resolve, doc: Math.random().toString(36).slice(2) };
  globalThis.__roboscopeSession = api;
  if (typeof module !== 'undefined' && module.exports) module.exports = api;
}());
