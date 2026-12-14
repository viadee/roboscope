/**
 * RoboScope browser sessions: the extension's side of docs/browser-session-protocol.md
 * (ADR-0009). One tab at a time is attached to one conversation's session; attach and
 * detach are explicit clicks in the side panel (sessions-panel.js), which asks this
 * module by message.
 *
 * Where the command stream lives: here, in the service worker. Chrome stops an idle
 * worker after 30 seconds, but every extension API call resets that timer (Chrome 110
 * and later), so while a tab is attached an API call every 20 seconds keeps the worker,
 * and with it the stream, alive (the documented "keep a service worker alive" pattern).
 * The side panel would end the session whenever the user closes it, and an offscreen
 * document needs a new permission and still has to message this worker for every tab
 * and scripting call. A stream that breaks (the server restarts, the network goes away)
 * is opened again with the attachment for up to a minute (RECONNECT); the server keeps
 * the session that long. If the worker is stopped (the extension is reloaded, the
 * browser closes), the attachment is gone with it and the server ends the session.
 *
 * Boundaries: a command acts only on the attached tab, comes only over this
 * attachment's stream from the server it was attached on, and runs only while the
 * tab's current address is within the command's `allowed` addresses and the
 * attachment's. What the page yields goes only to that server. The executor
 * (session-executor.js) runs fixed functions; nothing from the wire is evaluated.
 */
import './session-executor.js';
import { getSettings } from './roboscope-client.js';
import { t, getCurrentLanguage } from './translations.js';

const { addressAllowed } = globalThis.__roboscopeSession;

export const STATE = 'browserSession'; // chrome.storage.session: what the side panel shows
const EXECUTOR = 'src/session-executor.js';
const KEEPALIVE_MS = 20000;
const MARGIN_MS = 2000; // a result is posted before the server's timeout
const GRACE_MS = 200; // how long after an action a navigation it started is looked for
// A broken command stream is opened again every `delayMs` for `forMs`: shorter than the
// server waits for it (RECONNECT_SECONDS in backend/src/assistant/browser.py).
export const RECONNECT = { delayMs: 2000, forMs: 60000 };
// The protocol's keywords; Go To and Take Screenshot run here, the others in the page.
const KEYWORDS = ['Go To', 'Click', 'Fill Text', 'Type Text', 'Press Keys', 'Select Options By',
  'Check Checkbox', 'Hover', 'Get Text', 'Get Attribute', 'Wait For Elements State',
  'Observe Page', 'Count Matches', 'Take Screenshot'];
const READS = ['Get Text', 'Get Attribute', 'Wait For Elements State', 'Observe Page', 'Count Matches'];

let attached = null; // { conn, conversationId, tabId, target, addresses, attachment, stream, keepalive, ... }

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function request(conn, method, path, { body, headers = {}, signal } = {}) {
  if (!conn.serverUrl || !conn.apiToken) throw new Error(t('sessionNotConfigured', await getCurrentLanguage()));
  const res = await fetch(`${conn.serverUrl}/api/v1/browser-sessions${path}`, {
    method,
    signal,
    headers: {
      Authorization: `Bearer ${conn.apiToken}`, ...(body ? { 'Content-Type': 'application/json' } : {}), ...headers,
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) {
    let detail = await res.text().catch(() => '');
    try {
      detail = JSON.parse(detail).detail ?? detail;
    } catch (_) { /* not JSON */ }
    const text = typeof detail === 'string' ? detail : JSON.stringify(detail);
    const error = new Error(`${res.status}: ${text}`.slice(0, 400));
    error.status = res.status;
    throw error;
  }
  return res;
}

const describe = (s) => s && {
  conversationId: s.conversationId, tabId: s.tabId, target: s.target, connected: s.connected,
};

/** The user's sessions on the configured server, and the tab this extension holds. */
export async function list() {
  const conn = await getSettings();
  const sessions = await (await request(conn, 'GET', '')).json();
  return { sessions, attached: describe(attached) };
}

/** Attach tab `tabId` to the waiting session of conversation `conversationId`. */
export async function attach(conversationId, tabId) {
  const lang = await getCurrentLanguage();
  if (attached) throw new Error(t('sessionAlreadyAttached', lang));
  const conn = await getSettings();
  const sessions = await (await request(conn, 'GET', '')).json();
  const waiting = sessions.find((s) => s.conversation_id === conversationId && s.status === 'waiting');
  if (!waiting) throw new Error(t('sessionNotWaiting', lang));
  const tab = await chrome.tabs.get(tabId);
  if (!addressAllowed(tab.url, waiting.addresses)) throw new Error(t('sessionTabOutside', lang));
  const a = await (await request(conn, 'POST', `/${conversationId}/attach`, { body: { url: tab.url } })).json();
  if (attached) { // another attach finished meanwhile: this one is given back
    await request(conn, 'POST', `/${conversationId}/detach`, { body: { attachment: a.attachment } }).catch(() => {});
    throw new Error(t('sessionAlreadyAttached', lang));
  }
  const session = {
    conn, conversationId, tabId, target: a.target, addresses: a.addresses, attachment: a.attachment,
    stream: new AbortController(), connected: false, queue: Promise.resolve(),
    keepalive: setInterval(() => chrome.runtime.getPlatformInfo(), KEEPALIVE_MS),
  };
  attached = session;
  await show(session);
  await inject(session).catch(() => {}); // the mark; a page that refuses it is marked by the badge alone
  session.listening = listen(session);
  return describe(session);
}

/** Detach the attached tab: the session ends on the server. */
export async function detach() {
  const session = attached;
  if (!session) return;
  attached = null; // from here on, a command is dropped
  await request(session.conn, 'POST', `/${session.conversationId}/detach`, {
    body: { attachment: session.attachment },
  }).catch(() => {}); // ended on the server already
  await release(session);
}

/** Unmark the tab and close the stream. */
async function release(session) {
  session.stream.abort();
  clearInterval(session.keepalive);
  await Promise.allSettled([
    chrome.scripting.executeScript({
      target: { tabId: session.tabId, frameIds: [0] },
      func: () => globalThis.__roboscopeSession && globalThis.__roboscopeSession.unmark(),
    }),
    unbadge(session.tabId),
    chrome.storage.session.set({ [STATE]: null }),
  ]);
}

async function show(session) {
  const lang = await getCurrentLanguage();
  await chrome.storage.session.set({ [STATE]: describe(session) });
  await Promise.allSettled([
    chrome.action.setBadgeText({ tabId: session.tabId, text: 'RS' }),
    chrome.action.setBadgeBackgroundColor({ tabId: session.tabId, color: '#D4883E' }),
    chrome.action.setTitle({ tabId: session.tabId, title: t('sessionAttachedTitle', lang) }),
  ]);
}

function unbadge(tabId) {
  return Promise.allSettled([
    chrome.action.setBadgeText({ tabId, text: '' }),
    chrome.action.setTitle({ tabId, title: chrome.runtime.getManifest().name }),
  ]);
}

/** The executor in the tab's top frame, and the mark; the id of the document. */
async function inject(session) {
  const target = { tabId: session.tabId, frameIds: [0] };
  await chrome.scripting.executeScript({ target, files: [EXECUTOR] });
  const label = t('sessionMark', await getCurrentLanguage());
  const [{ result }] = await chrome.scripting.executeScript({
    target, func: (l) => globalThis.__roboscopeSession.mark(l) || globalThis.__roboscopeSession.doc, args: [label],
  });
  return result;
}

/** One server-sent event block: { event, data } or null. */
function parse(block) {
  let event = 'message';
  const data = [];
  for (const line of block.split('\n')) {
    if (line.startsWith('event:')) event = line.slice(6).trim();
    else if (line.startsWith('data:')) data.push(line.slice(5).replace(/^ /, ''));
  }
  if (!data.length) return null;
  try {
    return { event, data: JSON.parse(data.join('\n')) };
  } catch (_) {
    return null;
  }
}

/** Read the command stream until the session ends; open it again when it breaks. */
async function listen(session) {
  let until = Date.now() + RECONNECT.forMs;
  while (attached === session) {
    try {
      const res = await request(session.conn, 'GET', `/${session.conversationId}/commands`, {
        headers: { 'X-RoboScope-Attachment': session.attachment }, signal: session.stream.signal,
      });
      session.connected = true; // the connection is open when the response starts
      if (attached === session) await show(session);
      const reader = res.body.pipeThrough(new TextDecoderStream()).getReader();
      let buffer = '';
      for (;;) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += value.replace(/\r\n?/g, '\n');
        let i;
        while ((i = buffer.indexOf('\n\n')) >= 0) {
          const event = parse(buffer.slice(0, i));
          buffer = buffer.slice(i + 2);
          if (event && event.event === 'end') {
            if (attached === session) attached = null;
            await release(session);
            return;
          }
          if (event && event.event === 'command') {
            session.queue = session.queue.then(() => handle(session, event.data)).catch(() => {});
          }
        }
      }
    } catch (e) {
      if (e && e.status === 404) break; // the session is over on the server
    } // else refused, aborted or broken: tried again
    if (session.connected) { // it broke: a new time to open it again
      session.connected = false;
      until = Date.now() + RECONNECT.forMs;
      if (attached === session) await show(session).catch(() => {});
    }
    if (Date.now() >= until) break;
    await sleep(RECONNECT.delayMs);
  }
  if (attached === session) { // the stream stays closed: the session ends
    attached = null;
    await request(session.conn, 'POST', `/${session.conversationId}/detach`, {
      body: { attachment: session.attachment },
    }).catch(() => {});
    await release(session);
  }
}

/** Execute a command from the stream and post its result; the result, or null when
 *  no tab is attached (a command after detach is dropped). */
export function handleCommand(command) {
  return handle(attached, command);
}

async function handle(session, command) {
  if (!session || attached !== session || !command || typeof command !== 'object') return null;
  const result = await execute(session, command);
  if (attached !== session) return null;
  await request(session.conn, 'POST', `/${session.conversationId}/results`, {
    body: { attachment: session.attachment, id: String(command.id), ...result },
  }).catch(() => {}); // refused (late, or the session ended): the server said so to the chat
  return result;
}

async function execute(session, command) {
  const { keyword, args = {}, allowed } = command;
  // web pages only: a file:, ftp: or javascript: address never counts as inside
  const inside = (url) => /^https?:\/\//i.test(String(url))
    && addressAllowed(url, allowed) && addressAllowed(url, session.addresses);
  const until = Date.now() + (Number(command.timeout) || 30) * 1000 - MARGIN_MS;
  const target = { tabId: session.tabId, frameIds: [0] };
  let tab = {};
  let out;
  try {
    tab = await chrome.tabs.get(session.tabId);
    if (!inside(tab.url)) throw new Error('tab outside the target');
    if (!KEYWORDS.includes(keyword)) throw new Error(`Unknown keyword: ${keyword}`);
    if (keyword === 'Go To') {
      if (!inside(args.url)) throw new Error(`${args.url} is outside the target`);
      const doc = await inject(session);
      const hash = String(args.url).includes('#') && sameUrl(tab.url.split('#')[0], args.url.split('#')[0]);
      await chrome.tabs.update(session.tabId, { url: args.url });
      if (!await settle(session.tabId, until, doc, hash ? 'hash' : 'document', args.url)) {
        throw new Error(`Go To ${args.url}: the page did not load in time`);
      }
      await inject(session).catch(() => {});
      out = { status: 'PASS' };
    } else if (keyword === 'Take Screenshot') {
      if (!tab.active) throw new Error(t('sessionNotVisible', await getCurrentLanguage()));
      const data = await chrome.tabs.captureVisibleTab(tab.windowId, { format: 'png' });
      const now = await chrome.tabs.get(session.tabId);
      // the user may have switched tabs meanwhile: the picture must be of this tab, inside
      if (!now.active || !inside(now.url)) throw new Error(t('sessionNotVisible', await getCurrentLanguage()));
      out = { status: 'PASS', screenshot: data.replace(/^data:image\/png;base64,/, '') };
    } else {
      const doc = await inject(session);
      const [{ result }] = await chrome.scripting.executeScript({
        target, func: (c) => globalThis.__roboscopeSession.run(c), args: [{ keyword, args, allowed }],
      });
      out = result;
      if (!READS.includes(keyword)) await settle(session.tabId, until, doc, 'action');
    }
  } catch (e) {
    out = { status: 'FAIL', error: String((e && e.message) || e) };
  }
  tab = await chrome.tabs.get(session.tabId).catch(() => tab);
  return {
    output: null, error: null, screenshot: null, ...out, url: tab.url || '',
  };
}

/** 'old' while document `doc` (the executor's id there) is in the tab, 'new' once
 *  another document's DOM is loaded, null in between. */
async function documentState(tabId, doc) {
  try {
    const [{ result }] = await chrome.scripting.executeScript({
      target: { tabId, frameIds: [0] },
      injectImmediately: true,
      func: () => (document.readyState === 'loading' ? null : globalThis.__roboscopeSession?.doc || 'new'),
    });
    return result === null ? null : result === doc ? 'old' : 'new';
  } catch (_) {
    return null;
  }
}

const sameUrl = (a, b) => {
  try {
    return new URL(a).href === new URL(b).href;
  } catch (_) {
    return false;
  }
};

/** Wait for the navigation of a command until the new document's DOM is loaded;
 *  false at `until`. `mode`: 'document', Go To loads a document (also the one shown);
 *  'hash', Go To within the document to `url`; 'action', a navigation the action
 *  started within the grace time, if any.
 *  ponytail: a navigation an action starts later (after a request, from a timer) is not
 *  waited for; the next command's address check still sees where the tab is. */
async function settle(tabId, until, doc, mode, url) {
  const grace = Date.now() + GRACE_MS;
  let seen = false;
  while (Date.now() < until) {
    const [tab, state] = await Promise.all([chrome.tabs.get(tabId), documentState(tabId, doc)]);
    if (state === 'new') return true;
    if (state !== 'old' || tab.pendingUrl) seen = true;
    else if (mode === 'hash' && tab.status === 'complete' && sameUrl(tab.url, url)) return true;
    else if (mode === 'action' && (seen || Date.now() >= grace)) return true;
    await sleep(50);
  }
  return false;
}

/** The side panel's messages, the end of the tab, and a worker that restarted. */
export function install() {
  chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
    if (!message || message.operation !== 'browser-session') return false;
    // only the extension's own pages: never a content script in a web page
    if (sender.id !== chrome.runtime.id || !String(sender.url || '').startsWith(chrome.runtime.getURL(''))) {
      return false;
    }
    const actions = {
      list,
      attach: () => attach(Number(message.conversationId), Number(message.tabId)),
      detach,
    };
    if (!Object.hasOwn(actions, message.action)) return false;
    actions[message.action]().then(
      (result) => sendResponse({ ok: true, result }),
      (e) => sendResponse({ ok: false, error: String((e && e.message) || e) }),
    );
    return true;
  });
  chrome.tabs.onRemoved.addListener((tabId) => {
    if (attached && attached.tabId === tabId) detach();
  });
  chrome.tabs.onUpdated.addListener((tabId, info) => {
    if (attached && attached.tabId === tabId && info.status === 'complete') {
      show(attached).catch(() => {});
      inject(attached).catch(() => {});
    }
  });
  // A worker that starts finds no stream: a recorded attachment is over on the server.
  chrome.storage.session.get(STATE).then((saved) => {
    const old = saved && saved[STATE];
    if (old && !attached) {
      unbadge(old.tabId);
      chrome.storage.session.set({ [STATE]: null });
    }
  }).catch(() => {});
}
