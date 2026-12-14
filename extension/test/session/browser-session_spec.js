/**
 * The service worker's side of browser sessions (src/browser-session.js) against a
 * scripted server and a stubbed browser: attach, the command stream, the address
 * check before acting, results, detach, the end of a session. The boundaries get
 * tests that try to cross them: a tab that left the target, an unknown keyword, a
 * command after detach.
 */
const { expect } = require('chai');

const SERVER = 'https://roboscope.test';
const TAB = 7;

/** The browser: one tab, its address `tab.url`; what the extension did is recorded. */
const fresh = () => ({
  tab: { id: TAB, url: 'https://shop.test/orders', status: 'complete', active: true, windowId: 1 },
  scripts: [], // what was run in the tab: a file or a function's first line
  badge: {},
  updates: [],
  session: {},
  navigated: false,
  page: { result: { status: 'PASS', output: null, error: null } }, // what the executor answers
});

function browser() {
  const b = { ...fresh(), listeners: {} };
  const on = (name) => ({ addListener: (fn) => { b.listeners[name] = fn; } });
  Object.assign(chrome, {
    runtime: {
      id: 'ext', getURL: (p) => `chrome-extension://ext/${p}`, getManifest: () => ({ name: 'RoboScope Recorder' }),
      getPlatformInfo: async () => ({}), onMessage: on('message'),
    },
    i18n: { getUILanguage: () => 'en' },
    tabs: {
      get: async (id) => {
        if (id !== TAB || b.closed) throw new Error('No tab');
        return { ...b.tab };
      },
      update: async (id, { url }) => {
        b.updates.push(url);
        b.tab.url = url;
        b.navigated = true;
        return { ...b.tab };
      },
      captureVisibleTab: async () => 'data:image/png;base64,iVBORw0KGgo=',
      onRemoved: on('removed'),
      onUpdated: on('updated'),
    },
    scripting: {
      executeScript: async ({ target, files, func, args }) => {
        expect(target).to.deep.equal({ tabId: TAB, frameIds: [0] });
        const what = files ? files[0] : String(func).split('\n')[0];
        b.scripts.push(what);
        if (what.includes('.run(')) return [{ result: b.page.result, args }];
        if (what.includes('readyState')) return [{ result: b.navigated ? 'doc2' : 'doc1' }];
        if (what.includes('.mark(')) return [{ result: b.navigated ? 'doc2' : 'doc1' }];
        return [{ result: undefined }];
      },
    },
    action: {
      setBadgeText: async ({ tabId, text }) => { b.badge[tabId] = text; },
      setBadgeBackgroundColor: async () => {},
      setTitle: async () => {},
    },
    storage: {
      ...chrome.storage,
      local: Object.assign(chrome.storage.local, {
        get: async (keys) => ({ ...(typeof keys === 'object' ? keys : {}), serverUrl: SERVER, apiToken: 'rbs_token' }),
      }),
      session: {
        get: async (k) => ({ [k]: b.session[k] }),
        set: async (o) => Object.assign(b.session, o),
      },
      onChanged: on('storage'),
    },
  });
  return b;
}

/** The server: the list, attach, a command stream the test writes to, results, detach. */
function server() {
  const s = {
    sessions: [{ conversation_id: 3, conversation_title: 'Login', target: 'shop', addresses: ['shop.test'], status: 'waiting' }],
    calls: [],
    results: [],
    posted: null,
    down: false, // the server is unreachable (restarting): a request but the list fails
    gone: false, // the server ended the session: the stream answers 404
  };
  let stream;
  s.send = (event, data) => stream.enqueue(new TextEncoder().encode(`event: ${event}\r\ndata: ${JSON.stringify(data)}\r\n\r\n`));
  s.close = () => stream.close();
  s.result = () => new Promise((resolve) => { s.posted = resolve; });
  global.fetch = async (url, opts) => {
    const path = url.replace(`${SERVER}/api/v1/browser-sessions`, '');
    const call = { method: opts.method, path, headers: opts.headers, body: opts.body && JSON.parse(opts.body) };
    s.calls.push(call);
    expect(opts.headers.Authorization).to.equal('Bearer rbs_token');
    if (path === '') return new Response(JSON.stringify(s.sessions));
    if (path === '/3/attach') {
      return new Response(JSON.stringify({ attachment: 'k2', conversation_id: 3, target: 'shop', addresses: ['shop.test'] }));
    }
    if (s.down) throw new TypeError('Failed to fetch');
    if (path === '/3/commands') {
      if (s.gone) return new Response('{"detail":"No browser session in this conversation"}', { status: 404 });
      const body = new ReadableStream({ start: (c) => { stream = c; c.enqueue(new TextEncoder().encode(': connected\n\n')); } });
      opts.signal.addEventListener('abort', () => { try { stream.error(new Error('aborted')); } catch { /* closed */ } });
      return new Response(body, { headers: { 'Content-Type': 'text/event-stream' } });
    }
    if (path === '/3/results') {
      s.results.push(call.body);
      if (s.posted) s.posted(call.body);
      return new Response(null, { status: 204 });
    }
    if (path === '/3/detach') return new Response(null, { status: 204 });
    return new Response('{"detail":"not found"}', { status: 404 });
  };
  return s;
}

const tick = (ms = 20) => new Promise((r) => setTimeout(r, ms));
const command = (keyword, args = {}, extra = {}) => ({ id: `c-${keyword}`, keyword, args, allowed: ['shop.test'], timeout: 30, ...extra });

describe('browser sessions in the service worker', () => {
  let b;
  let s;
  let bs;
  const saved = { chrome: { ...chrome }, fetch: global.fetch };

  before(async () => {
    b = browser();
    bs = await import('../../src/browser-session.js');
    bs.install();
  });
  after(() => {
    Object.assign(chrome, saved.chrome);
    global.fetch = saved.fetch;
  });
  beforeEach(async () => {
    Object.assign(b, fresh());
    s = server();
  });
  afterEach(async () => {
    await bs.detach();
  });

  async function attach() {
    const out = await bs.attach(3, TAB);
    await tick();
    return out;
  }

  it('attaches the tab: the server is told its address, the tab is badged and marked, the stream opens', async () => {
    const out = await attach();
    expect(out).to.include({ conversationId: 3, tabId: TAB, target: 'shop' });
    const attachCall = s.calls.find((c) => c.path === '/3/attach');
    expect(attachCall.body).to.deep.equal({ url: 'https://shop.test/orders' });
    const stream = s.calls.find((c) => c.path === '/3/commands');
    expect(stream.method).to.equal('GET');
    expect(stream.headers['X-RoboScope-Attachment']).to.equal('k2');
    expect(stream.path).not.to.include('k2'); // the attachment never goes into a URL
    expect(b.badge[TAB]).to.equal('RS');
    expect(b.scripts).to.include('src/session-executor.js');
    expect(b.scripts.some((x) => x.includes('.mark('))).to.equal(true);
    expect(b.session.browserSession).to.include({ conversationId: 3, connected: true });
    expect((await bs.list()).attached).to.include({ conversationId: 3, connected: true });
  });

  it('refuses to attach a tab outside the target, and a session that does not wait', async () => {
    b.tab.url = 'https://elsewhere.test/';
    let error;
    await bs.attach(3, TAB).catch((e) => { error = e; });
    expect(error.message).to.match(/outside the target/);
    expect(s.calls.map((c) => c.path)).to.deep.equal(['']);
    b.tab.url = 'https://shop.test/';
    s.sessions[0].status = 'attached';
    await bs.attach(3, TAB).catch((e) => { error = e; });
    expect(error.message).to.match(/no longer waits/);
  });

  it('executes a command in the page and posts the result with the tab\'s address', async () => {
    await attach();
    b.page.result = { status: 'PASS', output: 'Hello', error: null };
    const posted = s.result();
    s.send('command', command('Get Text', { selector: '#total' }));
    expect(await posted).to.deep.equal({
      attachment: 'k2', id: 'c-Get Text', status: 'PASS', output: 'Hello', error: null, screenshot: null,
      url: 'https://shop.test/orders',
    });
  });

  it('Go To navigates and waits for the new document', async () => {
    await attach();
    const posted = s.result();
    s.send('command', command('Go To', { url: 'https://shop.test/cart' }));
    const r = await posted;
    expect(r).to.include({ status: 'PASS', url: 'https://shop.test/cart' });
    expect(b.updates).to.deep.equal(['https://shop.test/cart']);
  });

  it('Take Screenshot sends the visible tab as PNG', async () => {
    await attach();
    const posted = s.result();
    s.send('command', command('Take Screenshot'));
    expect(await posted).to.include({ status: 'PASS', screenshot: 'iVBORw0KGgo=' });
  });

  it('a tab that navigated outside the target is not acted on', async () => {
    await attach();
    b.tab.url = 'https://evil.test/';
    const before = b.scripts.length;
    const posted = s.result();
    s.send('command', command('Click', { selector: '#buy', button: 'left' }));
    expect(await posted).to.include({ status: 'FAIL', error: 'tab outside the target', url: 'https://evil.test/' });
    expect(b.scripts.length).to.equal(before); // nothing was run in the page
  });

  it('the attachment\'s addresses bound a command, whatever its allowed list says', async () => {
    await attach();
    b.tab.url = 'https://evil.test/';
    const r = await bs.handleCommand(command('Click', { selector: '#buy' }, { allowed: ['evil.test'] }));
    expect(r).to.include({ status: 'FAIL', error: 'tab outside the target' });
  });

  it('Go To outside the target is refused before navigating', async () => {
    await attach();
    const r = await bs.handleCommand(command('Go To', { url: 'https://evil.test/' }));
    expect(r).to.include({ status: 'FAIL', error: 'https://evil.test/ is outside the target' });
    expect(b.updates).to.deep.equal([]);
  });

  it('only web addresses count as inside the target', async () => {
    await attach();
    const r = await bs.handleCommand(command('Go To', { url: 'file://shop.test/etc/passwd' }));
    expect(r).to.include({ status: 'FAIL', error: 'file://shop.test/etc/passwd is outside the target' });
    expect(b.updates).to.deep.equal([]);
    b.tab.url = 'ftp://shop.test/';
    expect(await bs.handleCommand(command('Click', { selector: '#buy' }))).to.include({ error: 'tab outside the target' });
  });

  it('a screenshot of a tab that stopped being the visible one is not sent', async () => {
    await attach();
    const capture = chrome.tabs.captureVisibleTab;
    chrome.tabs.captureVisibleTab = async () => {
      b.tab.active = false; // the user switched tabs while the picture was taken
      return 'data:image/png;base64,b3RoZXI=';
    };
    try {
      const r = await bs.handleCommand(command('Take Screenshot'));
      expect(r).to.include({ status: 'FAIL', screenshot: null });
    } finally {
      chrome.tabs.captureVisibleTab = capture;
    }
  });

  it('an unknown keyword is refused and nothing runs in the page', async () => {
    await attach();
    const before = b.scripts.length;
    const r = await bs.handleCommand(command('Evaluate JavaScript', { function: '() => document.cookie' }));
    expect(r).to.include({ status: 'FAIL', error: 'Unknown keyword: Evaluate JavaScript' });
    expect(b.scripts.length).to.equal(before);
  });

  it('detaches on a click: the server is told, the tab is unmarked, a later command is dropped', async () => {
    await attach();
    await bs.detach();
    const detach = s.calls.find((c) => c.path === '/3/detach');
    expect(detach.body).to.deep.equal({ attachment: 'k2' });
    expect(b.badge[TAB]).to.equal('');
    expect(b.scripts.some((x) => x.includes('unmark'))).to.equal(true);
    expect(b.session.browserSession).to.equal(null);
    const calls = s.calls.length;
    const scripts = b.scripts.length;
    expect(await bs.handleCommand(command('Click', { selector: '#buy' }))).to.equal(null);
    expect(s.calls.length).to.equal(calls); // nothing posted
    expect(b.scripts.length).to.equal(scripts); // nothing run
  });

  it('detaches when the tab closes', async () => {
    await attach();
    b.listeners.removed(TAB);
    await tick();
    expect(s.calls.some((c) => c.path === '/3/detach')).to.equal(true);
    expect((await bs.list()).attached).to.equal(null);
  });

  it('ends when the server ends the session, without a detach', async () => {
    await attach();
    s.send('end', { reason: 'stopped' });
    await tick();
    expect((await bs.list()).attached).to.equal(null);
    expect(s.calls.some((c) => c.path === '/3/detach')).to.equal(false);
    expect(b.badge[TAB]).to.equal('');
  });

  describe('a stream that breaks', () => {
    let saved;
    beforeEach(() => {
      saved = { ...bs.RECONNECT };
      Object.assign(bs.RECONNECT, { delayMs: 10, forMs: 100 });
    });
    afterEach(() => Object.assign(bs.RECONNECT, saved));

    it('is opened again with the attachment (a server restart), and the commands go on', async () => {
      await attach();
      s.down = true; // the server goes away: the stream breaks, a reconnect fails
      s.close();
      await tick(40);
      expect((await bs.list()).attached).to.include({ conversationId: 3, connected: false });
      expect(b.badge[TAB]).to.equal('RS'); // still marked while it reconnects
      s.down = false; // the server is back
      await tick(40);
      const streams = s.calls.filter((c) => c.path === '/3/commands');
      expect(streams.length).to.be.at.least(2);
      expect(streams.every((c) => c.headers['X-RoboScope-Attachment'] === 'k2')).to.equal(true);
      expect((await bs.list()).attached).to.include({ conversationId: 3, connected: true });
      expect(s.calls.some((c) => c.path === '/3/detach')).to.equal(false);
      const posted = s.result();
      s.send('command', command('Get Text', { selector: '#total' }));
      expect(await posted).to.include({ id: 'c-Get Text', attachment: 'k2' });
    });

    it('ends the attachment when it cannot be opened again in time', async () => {
      await attach();
      s.down = true;
      s.close();
      await tick(200);
      expect((await bs.list()).attached).to.equal(null);
      expect(b.badge[TAB]).to.equal('');
    });

    it('ends the attachment at once when the server has ended the session', async () => {
      await attach();
      s.gone = true;
      s.close();
      await tick(40);
      expect((await bs.list()).attached).to.equal(null);
      expect(s.calls.filter((c) => c.path === '/3/commands').length).to.equal(2); // no more tries
      expect(b.badge[TAB]).to.equal('');
    });
  });

  it('answers only the extension\'s own pages, never a content script', async () => {
    const answer = (sender) => new Promise((resolve) => {
      const kept = b.listeners.message({ operation: 'browser-session', action: 'list' }, sender, resolve);
      if (!kept) resolve('ignored');
    });
    expect(await answer({ id: 'ext', url: 'https://shop.test/', tab: { id: TAB } })).to.equal('ignored');
    expect(await answer({ id: 'other', url: 'chrome-extension://other/x.html' })).to.equal('ignored');
    const ok = await answer({ id: 'ext', url: 'chrome-extension://ext/src/popup.html' });
    expect(ok.ok).to.equal(true);
    expect(ok.result.sessions).to.have.length(1);
  });
});
