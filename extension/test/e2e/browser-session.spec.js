/**
 * A browser session end to end (#117, docs/browser-session-protocol.md): a running
 * RoboScope backend, a scripted stand-in model, Chromium with the extension loaded
 * and a page on 127.0.0.1 as the target. The assistant's session waits for a tab,
 * the side panel attaches it on a click, steps and an observation run in the page,
 * a tab that left the target is not acted on, and the side panel detaches it.
 *
 * Needs a backend with the assistant and test building switched on and a database
 * of its own; skipped without ROBOSCOPE_URL. For example (from backend/):
 *
 *   DATABASE_URL=sqlite:////tmp/e2e.db SECRET_KEY=<32+ chars> \
 *   ROBOSCOPE_FEATURE_ASSISTANT=true ROBOSCOPE_FEATURE_ASSISTANT_TEST_BUILDING=true \
 *   .venv/bin/uvicorn src.main:app --port 8917
 *   ROBOSCOPE_URL=http://127.0.0.1:8917 HEADLESS=1 npx playwright test test/e2e/browser-session.spec.js
 */
const fs = require('fs');
const os = require('os');
const path = require('path');
const http = require('http');
const { test, expect } = require('@playwright/test');
const { launchExtension, openPopup, cleanup } = require('./setup');

const SERVER = process.env.ROBOSCOPE_URL;
const API = `${SERVER}/api/v1`;

test.skip(!SERVER, 'needs a running backend: ROBOSCOPE_URL');

/** A server on a free port of 127.0.0.1; `handle(req, res, body)`. */
async function listen(handle) {
  const server = http.createServer(async (req, res) => {
    let body = '';
    for await (const chunk of req) body += chunk;
    handle(req, res, body);
  });
  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  return { server, port: server.address().port };
}

/** The target: a shop page with a button, a field and a link to a second page. */
const PAGES = {
  '/': `<!doctype html><title>Shop</title><h1>Shop</h1>
    <p id="status">Nothing bought</p>
    <input id="q" aria-label="Search">
    <button id="buy" onclick="document.getElementById('status').textContent = 'Bought ' + document.getElementById('q').value">Buy</button>
    <a href="/cart">Cart</a>`,
  '/cart': '<!doctype html><title>Cart</title><h1 id="cart">Your cart</h1><button>Pay</button>',
};

/** The scripted stand-in model (OpenAI-compatible streaming, as e2e/fixtures/scripted-model.ts). */
function model() {
  const queue = [];
  let n = 1;
  const handle = (req, res) => {
    const reply = queue.shift() || { text: 'No scripted reply left.' };
    res.writeHead(200, { 'Content-Type': 'text/event-stream' });
    const send = (d) => res.write(`data: ${JSON.stringify(d)}\n\n`);
    if (reply.text) send({ choices: [{ index: 0, delta: { content: reply.text } }] });
    (reply.calls || []).forEach(([name, args], index) => send({
      choices: [{
        index: 0,
        delta: {
          tool_calls: [{ index, id: `call_${n++}`, type: 'function', function: { name, arguments: JSON.stringify(args) } }],
        },
      }],
    }));
    send({ choices: [{ index: 0, delta: {}, finish_reason: reply.calls ? 'tool_calls' : 'stop' }], usage: { total_tokens: 10 } });
    res.end('data: [DONE]\n\n');
  };
  return { queue, handle };
}

async function api(token, method, p, body) {
  const res = await fetch(`${API}${p}`, {
    method,
    headers: { Authorization: `Bearer ${token}`, 'Content-Type': 'application/json' },
    body: body ? JSON.stringify(body) : undefined,
  });
  const text = await res.text();
  if (!res.ok) throw new Error(`${method} ${p}: ${res.status} ${text}`);
  return text.startsWith('{') || text.startsWith('[') ? JSON.parse(text) : text;
}

/** The tool results of a finished stream, by call id. */
function results(sse) {
  const out = [];
  for (const block of sse.split('\n\n')) {
    const event = /^event: (.*)$/m.exec(block);
    const data = /^data: (.*)$/m.exec(block);
    if (event && event[1] === 'tool_result') out.push(JSON.parse(data[1]).content);
  }
  return out;
}

test('a session in the user browser: attach, steps, the address check, detach', async () => {
  test.setTimeout(180000);
  const target = await listen((req, res) => {
    const page = PAGES[req.url.split('?')[0]];
    res.writeHead(page ? 200 : 404, { 'Content-Type': 'text/html' });
    res.end(page || 'not found');
  });
  const scripted = model();
  const llm = await listen((req, res) => scripted.handle(req, res));
  const shop = `http://127.0.0.1:${target.port}`;
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'roboscope-browser-session-'));
  fs.writeFileSync(path.join(dir, 'targets.toml'), `[shop]\ntechnology = "web"\naddresses = ["127.0.0.1:${target.port}"]\n`);

  const login = await fetch(`${API}/auth/login`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ email: 'admin@roboscope.local', password: 'admin123' }),
  });
  const admin = (await login.json()).access_token;
  // A browser session needs the environment's variables, not its Python: the server's own will do.
  const env = await api(admin, 'POST', '/environments', { name: `browser-session-${Date.now()}`, venv_mode: 'system' });
  const repo = await api(admin, 'POST', '/repos', {
    name: `browser-session-${Date.now()}`, repo_type: 'local', local_path: dir, environment_id: env.id,
  });
  const provider = await api(admin, 'POST', '/ai/providers', {
    name: 'Scripted browser-session model', provider_type: 'ollama', api_base_url: `http://127.0.0.1:${llm.port}/v1`,
    model_name: 'scripted', supports_tools: true, assistant_opt_in: true,
  });
  const token = (await api(admin, 'POST', '/webhooks/tokens', { name: 'extension e2e', role: 'editor' })).token;

  const { context, worker, extensionId, userDataDir } = await launchExtension();
  try {
    await worker.evaluate(([serverUrl, apiToken]) => chrome.storage.local.set({ serverUrl, apiToken }), [SERVER, token]);

    // The assistant proposes a session in the user's browser; the user approves it.
    const conv = await api(admin, 'POST', '/assistant/conversations');
    scripted.queue.push(
      { calls: [['propose_session_start', { repo_id: repo.id, target: 'shop', runs_in: 'browser' }]] },
      { text: 'Please approve.' },
    );
    await api(admin, 'POST', `/assistant/conversations/${conv.id}/messages`, { content: 'test the shop in my browser', locale: 'en' });
    const pending = (await api(admin, 'GET', `/assistant/conversations/${conv.id}`)).actions[0];
    scripted.queue.push({ text: 'Attach a tab in the extension.' });
    const digests = { [pending.id]: pending.digest };
    await api(admin, 'POST', `/assistant/conversations/${conv.id}/actions/${pending.id}/approve`, { digests });
    expect(await api(admin, 'GET', `/sessions/${conv.id}`)).toMatchObject({ runs_in: 'browser', status: 'waiting' });

    // The side panel offers the waiting session for the tab that shows the target.
    const popup = await openPopup(context, extensionId);
    const tab = await context.newPage();
    await tab.goto(`${shop}/`);
    await tab.bringToFront();
    await popup.locator('#sessions-refresh').click();
    const item = popup.locator('[data-testid="session"]');
    await expect(item).toContainText('shop');
    await item.locator('[data-testid="attach"]').click();
    await expect(item).toContainText('attached', { timeout: 10000 });
    await expect(tab.locator('roboscope-attached')).toHaveCount(1);
    const badge = await worker.evaluate(async () => {
      const [t] = await chrome.tabs.query({ url: 'http://127.0.0.1/*' });
      return chrome.action.getBadgeText({ tabId: t.id });
    });
    expect(badge).toBe('RS');
    expect(await api(admin, 'GET', `/sessions/${conv.id}`)).toMatchObject({ status: 'attached' });

    // Steps and an observation run in the tab.
    const step = (keyword, ...args) => ['session_step', { keyword, args }];
    scripted.queue.push(
      { calls: [step('Fill Text', '#q', 'shoes'), step('Click', 'text=Buy'), step('Get Text', '#status'), ['observe_session', {}]] },
      { text: 'done' },
    );
    let out = results(await api(admin, 'POST', `/assistant/conversations/${conv.id}/messages`, { content: 'buy', locale: 'en' }));
    expect(out[0]).toBe('PASS');
    expect(out[1]).toBe('PASS');
    expect(out[2]).toBe('PASS  Bought shoes');
    expect(out[3]).toContain('page "Shop"');
    expect(out[3]).toMatch(/textbox "Search"|#q/);
    await expect(tab.locator('#status')).toHaveText('Bought shoes');

    scripted.queue.push({ calls: [step('Click', 'text=Cart'), step('Get Text', '#cart')] }, { text: 'done' });
    out = results(await api(admin, 'POST', `/assistant/conversations/${conv.id}/messages`, { content: 'cart', locale: 'en' }));
    expect(out).toEqual(['PASS', 'PASS  Your cart']);
    await expect(tab).toHaveURL(`${shop}/cart`);
    await expect(tab.locator('roboscope-attached')).toHaveCount(1); // marked again after the navigation

    // The tab leaves the target (localhost is not 127.0.0.1): the extension does not act.
    await tab.goto(`http://localhost:${target.port}/`);
    scripted.queue.push({ calls: [step('Click', '#buy')] }, { text: 'done' });
    out = results(await api(admin, 'POST', `/assistant/conversations/${conv.id}/messages`, { content: 'buy again', locale: 'en' }));
    expect(out[0]).toContain('has left target shop');
    await expect(tab.locator('#status')).toHaveText('Nothing bought');
    await tab.goto(`${shop}/`);

    // Detach on a click: the session ends and the tab is unmarked.
    await tab.bringToFront();
    await popup.locator('#sessions-refresh').click();
    await popup.locator('[data-testid="detach"]').click();
    await expect.poll(() => api(admin, 'GET', `/sessions/${conv.id}`)).toBe('null');
    await expect(tab.locator('roboscope-attached')).toHaveCount(0);
    const conversation = await api(admin, 'GET', `/assistant/conversations/${conv.id}`);
    expect(conversation.messages.at(-1).content).toContain('detached in the extension');

    await api(admin, 'DELETE', `/assistant/conversations/${conv.id}`);
  } finally {
    await cleanup(context, userDataDir);
    await api(admin, 'DELETE', `/ai/providers/${provider.id}`).catch(() => {});
    await api(admin, 'DELETE', `/repos/${repo.id}`).catch(() => {});
    await api(admin, 'DELETE', `/environments/${env.id}`).catch(() => {});
    target.server.close();
    llm.server.close();
    fs.rmSync(dir, { recursive: true, force: true });
  }
});
