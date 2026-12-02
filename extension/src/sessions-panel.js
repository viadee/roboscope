/**
 * The side panel's "RoboScope sessions": the user's browser sessions on the
 * configured server, "attach this tab" for a waiting one when the active tab shows
 * one of its addresses (and why not otherwise), and "detach" for the attached one.
 * Attach and detach are explicit clicks; browser-session.js does the work.
 */
import './session-executor.js';
import { isConfigured } from './roboscope-client.js';
import { t, getCurrentLanguage } from './translations.js';

const { addressAllowed } = globalThis.__roboscopeSession;
const POLL_MS = 5000; // a session the user approves in the chat appears without a click
const $ = (id) => document.getElementById(id);
let lang = 'en';
let shown = ''; // what the list shows now: it is rebuilt only when that changes

function ask(action, extra = {}) {
  return chrome.runtime.sendMessage({ operation: 'browser-session', action, ...extra }).then((r) => {
    if (!r || !r.ok) throw new Error(r ? r.error : 'no answer');
    return r.result;
  });
}

function el(tag, className, text) {
  const e = document.createElement(tag);
  if (className) e.className = className;
  if (text !== undefined) e.textContent = text;
  return e;
}

function button(label, onClick, testId) {
  const b = el('button', 'btn btn-secondary btn-small', label);
  b.type = 'button';
  b.dataset.testid = testId;
  b.addEventListener('click', async () => {
    b.disabled = true;
    let error = null;
    try {
      await onClick();
    } catch (e) {
      error = e;
    }
    shown = '';
    await render();
    if (error) fail(error); // after the render, which hides the last error
  });
  return b;
}

function fail(e) {
  const error = $('sessions-error');
  error.textContent = String((e && e.message) || e);
  error.classList.remove('hidden');
}

const fill = (key, values) => t(key, lang).replace(/\{(\w+)\}/g, (_, k) => values[k] ?? '');

async function render() {
  let data;
  let tab;
  try {
    [data, [tab]] = await Promise.all([ask('list'), chrome.tabs.query({ active: true, currentWindow: true })]);
  } catch (e) {
    fail(e);
    return;
  }
  const key = JSON.stringify([data, tab && tab.id, tab && tab.url]);
  if (key === shown) return;
  shown = key;
  $('sessions-error').classList.add('hidden');
  $('sessions-hint').textContent = t(data.sessions.length ? 'sessionsHint' : 'sessionsNone', lang);
  const list = $('sessions-list');
  list.replaceChildren();
  for (const s of data.sessions) {
    const mine = data.attached && data.attached.conversationId === s.conversation_id ? data.attached : null;
    const item = el('li', `sessions-item${mine ? ' attached' : ''}`);
    item.dataset.testid = 'session';
    item.append(el('strong', '', `${s.conversation_title || s.conversation_id} · ${s.target}`));
    item.append(el('span', 'sessions-addresses', s.addresses.join(', ')));
    let state = 'sessionWaiting';
    if (mine) {
      if (!mine.connected) state = 'sessionConnecting';
      else state = tab && tab.id === mine.tabId ? 'sessionAttachedHere' : 'sessionAttachedOtherTab';
    } else if (s.status === 'attached') state = 'sessionAttachedElsewhere';
    item.append(el('span', 'sessions-state', t(state, lang)));
    if (mine) {
      item.append(button(t('sessionDetach', lang), () => ask('detach'), 'detach'));
    } else if (s.status === 'waiting' && data.attached) {
      item.append(el('p', 'sessions-reason', t('sessionAlreadyAttached', lang)));
    } else if (s.status === 'waiting') {
      if (tab && addressAllowed(tab.url, s.addresses)) {
        item.append(button(t('sessionAttach', lang),
          () => ask('attach', { conversationId: s.conversation_id, tabId: tab.id }), 'attach'));
      } else {
        const address = tab && tab.url ? tab.url.slice(0, 120) : '-';
        item.append(el('p', 'sessions-reason',
          fill('sessionTabOutsideReason', { address, target: s.target, addresses: s.addresses.join(', ') })));
      }
    }
    list.append(item);
  }
}

async function init() {
  if (!await isConfigured()) return;
  lang = await getCurrentLanguage();
  $('sessions').classList.remove('hidden');
  $('sessions-title').textContent = t('sessionsTitle', lang);
  $('sessions-refresh').textContent = t('sessionsRefresh', lang);
  $('sessions-refresh').addEventListener('click', () => {
    shown = '';
    render();
  });
  chrome.tabs.onActivated.addListener(() => render());
  chrome.tabs.onUpdated.addListener((_, info) => (info.url || info.status) && render());
  chrome.storage.onChanged.addListener((changes, area) => area === 'session' && changes.browserSession && render());
  setInterval(render, POLL_MS);
  await render();
}

document.addEventListener('DOMContentLoaded', init);
