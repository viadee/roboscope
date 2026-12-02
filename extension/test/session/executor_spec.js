/**
 * The executor of browser sessions (src/session-executor.js) against a document:
 * docs/browser-session-protocol.md, keywords, selectors, strict mode, waiting,
 * the address check, the observation.
 */
const { expect } = require('chai');
const session = require('../../src/session-executor');

const ALLOWED = ['shop.test'];
const run = (keyword, args = {}, wait = 150) => session.run({ keyword, args, allowed: ALLOWED }, { wait });

describe('browser session executor', () => {
  const proto = window.Element.prototype;
  const original = { rect: proto.getBoundingClientRect, offset: Object.getOwnPropertyDescriptor(window.HTMLElement.prototype, 'offsetParent') };

  before(() => {
    // jsdom has no layout: an element is 10x10 unless it, or an ancestor, is hidden
    proto.getBoundingClientRect = function rect() {
      const hidden = this.closest('[hidden], .gone');
      const size = hidden ? 0 : 10;
      return { x: 0, y: 0, left: 0, top: 0, right: size, bottom: size, width: size, height: size };
    };
    Object.defineProperty(window.HTMLElement.prototype, 'offsetParent', { configurable: true, get() { return document.body; } });
  });
  after(() => {
    proto.getBoundingClientRect = original.rect;
    if (original.offset) Object.defineProperty(window.HTMLElement.prototype, 'offsetParent', original.offset);
    testDom.reconfigure({ url: 'about:blank' });
    document.body.innerHTML = '';
  });
  beforeEach(() => {
    testDom.reconfigure({ url: 'https://shop.test/orders' });
    document.body.innerHTML = '';
    document.title = 'Orders';
  });

  const page = (html) => {
    document.body.innerHTML = html;
  };
  const events = (el, ...types) => {
    const seen = [];
    types.forEach((t) => el.addEventListener(t, (e) => seen.push(`${t}${e.button ? `:${e.button}` : ''}`)));
    return seen;
  };

  describe('addresses (targets.py)', () => {
    const cases = [
      ['https://shop.test/cart', ['shop.test'], true],
      ['https://a.shop.test/', ['*.shop.test'], true],
      ['https://a.b.shop.test/', ['*.shop.test'], false],
      ['https://shop.test/', ['*.shop.test'], false],
      ['https://shop.test:8443/x', ['shop.test:8443'], true],
      ['https://shop.test/x', ['shop.test:8443'], false],
      ['http://shop.test/', ['https://shop.test'], false],
      ['https://shop.test/', ['https://shop.test/some/path'], true],
      ['http://localhost:4000/', ['localhost:4000'], true],
      ['http://localhost/', ['localhost:80'], true],
      ['http://localhost:81/', ['localhost:80'], false],
      ['https://evil.test/?shop.test', ['shop.test'], false],
      ['https://shop.test.evil.test/', ['shop.test'], false],
      ['https://shop.test/', ['file:shop.test'], false],
      ['about:blank', ['shop.test'], false],
      ['', ['shop.test'], false],
      ['https://shop.test/', undefined, false],
    ];
    for (const [url, entries, ok] of cases) {
      it(`${url || '(none)'} within ${JSON.stringify(entries)}: ${ok}`, () => {
        expect(session.addressAllowed(url, entries)).to.equal(ok);
      });
    }
  });

  describe('selectors', () => {
    const ids = (selector) => session.resolve(selector).map((e) => e.id);

    it('css, xpath, text, id, data-testid and role', () => {
      page(`<form id="login"><button id="save" class="primary" data-testid="save-btn">Save</button>
        <button id="cancel">Cancel order</button><input id="q" aria-label="Search"></form>`);
      expect(ids('#save')).to.deep.equal(['save']);
      expect(ids('css=form#login button.primary')).to.deep.equal(['save']);
      expect(ids('//button[@id="cancel"]')).to.deep.equal(['cancel']);
      expect(ids('xpath=//form//input')).to.deep.equal(['q']);
      expect(ids('text=cancel')).to.deep.equal(['cancel']);
      expect(ids('text="Cancel"')).to.deep.equal([]);
      expect(ids('text="Cancel order"')).to.deep.equal(['cancel']);
      expect(ids('id=q')).to.deep.equal(['q']);
      expect(ids('data-testid=save-btn')).to.deep.equal(['save']);
      expect(ids('role=button[name="Save"]')).to.deep.equal(['save']);
      expect(ids('role=textbox[name="Search"]')).to.deep.equal(['q']);
      expect(ids('role=button')).to.deep.equal(['save', 'cancel']);
    });

    it('chains into a match and its open shadow root, and picks with nth', () => {
      page('<div id="card"></div><button id="outside">Buy</button>');
      const root = document.getElementById('card').attachShadow({ mode: 'open' });
      root.innerHTML = '<button id="inner">Buy</button>';
      expect(ids('#card >> button')).to.deep.equal(['inner']);
      expect(ids('button')).to.have.members(['outside', 'inner']); // css pierces open roots
      expect(ids('button >> nth=1')).to.have.length(1);
      expect(ids('button >> nth=5')).to.deep.equal([]);
      expect(ids('#card >> xpath=//button')).to.deep.equal([]); // xpath never enters a shadow root
    });

    it('refuses frames and engines the document does not list', async () => {
      page('<iframe id="f"></iframe>');
      expect((await run('Click', { selector: 'iframe#f >>> #inner' })).error).to.match(/Frames .* not supported/);
      expect((await run('Click', { selector: 'internal:role=button' })).error).to.match(/not supported/);
      expect((await run('Click', { selector: 'div[' })).error).to.match(/Invalid selector/);
    });
  });

  describe('the address check before acting', () => {
    it('refuses a command when the page is outside the allowed addresses, and acts on nothing', async () => {
      page('<button id="buy">Buy</button>');
      const seen = events(document.getElementById('buy'), 'click');
      testDom.reconfigure({ url: 'https://evil.test/' });
      const r = await run('Click', { selector: '#buy' });
      expect(r).to.deep.equal({ status: 'FAIL', output: null, error: 'tab outside the target' });
      expect(seen).to.deep.equal([]);
    });

    it('refuses a command without an allowed list', async () => {
      page('<button id="buy">Buy</button>');
      const r = await session.run({ keyword: 'Click', args: { selector: '#buy' } }, { wait: 50 });
      expect(r.error).to.equal('tab outside the target');
    });

    it('refuses an unknown keyword', async () => {
      const r = await run('Evaluate JavaScript', { selector: '#x', function: 'alert(1)' });
      expect(r).to.deep.equal({ status: 'FAIL', output: null, error: 'Unknown keyword: Evaluate JavaScript' });
      expect((await run('toString')).error).to.equal('Unknown keyword: toString');
    });
  });

  describe('keywords', () => {
    it('Click clicks with the button asked for', async () => {
      page('<button id="buy">Buy</button>');
      const seen = events(document.getElementById('buy'), 'mousedown', 'click', 'contextmenu');
      expect(await run('Click', { selector: '#buy', button: 'left' })).to.include({ status: 'PASS', output: null });
      await run('Click', { selector: '#buy', button: 'right' });
      expect(seen).to.deep.equal(['mousedown', 'click', 'mousedown:2', 'contextmenu:2']);
    });

    it('a selector matching several elements is a strict mode violation; nth picks one', async () => {
      page('<button class="b">A</button><button class="b">B</button>');
      const r = await run('Click', { selector: 'button.b' });
      expect(r.status).to.equal('FAIL');
      expect(r.error).to.equal('strict mode violation: button.b resolved to 2 elements');
      const second = events(document.querySelectorAll('button')[1], 'click');
      expect((await run('Click', { selector: 'button.b >> nth=1' })).status).to.equal('PASS');
      expect(second).to.deep.equal(['click']);
    });

    it('a selector that matches nothing fails after the wait', async () => {
      page('<button id="buy">Buy</button>');
      const started = Date.now();
      const r = await run('Click', { selector: '#nothing' }, 200);
      expect(Date.now() - started).to.be.at.least(190);
      expect(r).to.deep.equal({ status: 'FAIL', output: null, error: 'Element not found: #nothing' });
    });

    it('an action waits for its element to appear and become visible and enabled', async () => {
      page('<div id="slot"></div>');
      setTimeout(() => {
        document.getElementById('slot').innerHTML = '<button id="late" disabled class="gone">Late</button>';
      }, 30);
      setTimeout(() => document.getElementById('late').classList.remove('gone'), 60);
      setTimeout(() => document.getElementById('late').removeAttribute('disabled'), 90);
      const clicked = new Promise((resolve) => document.addEventListener('click', resolve, { once: true }));
      expect((await run('Click', { selector: '#late' }, 2000)).status).to.equal('PASS');
      await clicked;
    });

    it('a disabled element fails with its state after the wait', async () => {
      page('<button id="buy" disabled>Buy</button>');
      expect((await run('Click', { selector: '#buy' }, 100)).error).to.equal('Element #buy is not enabled after 100 ms');
    });

    it('Fill Text replaces the value and fires input and change', async () => {
      page('<input id="q" value="old">');
      const q = document.getElementById('q');
      const seen = events(q, 'input', 'change');
      expect((await run('Fill Text', { selector: '#q', txt: 'shop-user', force: false })).status).to.equal('PASS');
      expect(q.value).to.equal('shop-user');
      expect(seen).to.deep.equal(['input', 'change']);
      page('<input id="c" type="checkbox">');
      expect((await run('Fill Text', { selector: '#c', txt: 'x', force: true })).error).to.match(/not an <input>/);
    });

    it('Type Text types key by key, after clearing unless clear is false', async () => {
      page('<input id="q" value="ab">');
      const q = document.getElementById('q');
      const keys = [];
      q.addEventListener('keydown', (e) => keys.push(e.key));
      await run('Type Text', { selector: '#q', txt: 'xy', delay: 0, clear: true });
      expect(q.value).to.equal('xy');
      expect(keys).to.deep.equal(['x', 'y']);
      await run('Type Text', { selector: '#q', txt: 'z', delay: 5, clear: false });
      expect(q.value).to.equal('xyz');
    });

    it('Press Keys presses each key; Enter submits the form', async () => {
      page('<form id="f"><input id="q"></form>');
      const q = document.getElementById('q');
      let submitted = 0;
      document.getElementById('f').addEventListener('submit', (e) => {
        e.preventDefault();
        submitted++;
      });
      const combos = [];
      q.addEventListener('keydown', (e) => combos.push(`${e.ctrlKey ? 'C+' : ''}${e.key}`));
      expect((await run('Press Keys', { selector: '#q', keys: ['a', 'Control+a', 'Enter'] })).status).to.equal('PASS');
      expect(q.value).to.equal('a');
      expect(combos).to.deep.equal(['a', 'C+Control', 'C+a', 'Enter']);
      expect(submitted).to.equal(1);
    });

    it('Select Options By value, label, text and index', async () => {
      page(`<select id="s"><option value="1">One</option><option value="2" label="Two!">Two</option></select>
        <select id="m" multiple><option value="a">A</option><option value="b">B</option></select>`);
      const s = document.getElementById('s');
      const changes = events(s, 'change');
      await run('Select Options By', { selector: '#s', attribute: 'value', values: ['2'] });
      expect(s.value).to.equal('2');
      await run('Select Options By', { selector: '#s', attribute: 'text', values: ['One'] });
      expect(s.value).to.equal('1');
      await run('Select Options By', { selector: '#s', attribute: 'label', values: ['Two!'] });
      expect(s.value).to.equal('2');
      await run('Select Options By', { selector: '#s', attribute: 'index', values: ['0'] });
      expect(s.value).to.equal('1');
      expect(changes).to.have.length(4);
      await run('Select Options By', { selector: '#m', attribute: 'value', values: ['a', 'b'] });
      expect([...document.getElementById('m').selectedOptions].map((o) => o.value)).to.deep.equal(['a', 'b']);
      const missing = await run('Select Options By', { selector: '#s', attribute: 'value', values: ['9'] });
      expect(missing.error).to.equal('Option not found in #s: value=9');
    });

    it('Check Checkbox checks once and leaves a checked box alone', async () => {
      page('<input id="c" type="checkbox"><input id="d" type="checkbox" checked><button id="b">x</button>');
      const d = events(document.getElementById('d'), 'click');
      await run('Check Checkbox', { selector: '#c', force: false });
      await run('Check Checkbox', { selector: '#d', force: false });
      expect(document.getElementById('c').checked).to.equal(true);
      expect(document.getElementById('d').checked).to.equal(true);
      expect(d).to.deep.equal([]);
      expect((await run('Check Checkbox', { selector: '#b' })).error).to.match(/not a checkbox/);
    });

    it('Hover moves the pointer over the element', async () => {
      page('<a id="menu" href="#">Menu</a>');
      const seen = events(document.getElementById('menu'), 'mouseover', 'mouseenter', 'mousemove');
      expect((await run('Hover', { selector: '#menu' })).status).to.equal('PASS');
      expect(seen).to.deep.equal(['mouseover', 'mouseenter', 'mousemove']);
    });

    it('Get Text reads the text or an input\'s value; Get Attribute an attribute', async () => {
      page('<p id="total"> 3 items </p><input id="q" value="typed"><a id="l" href="/cart">Cart</a>');
      expect(await run('Get Text', { selector: '#total' })).to.include({ status: 'PASS', output: ' 3 items ' });
      expect((await run('Get Text', { selector: '#q' })).output).to.equal('typed');
      expect((await run('Get Attribute', { selector: '#l', attribute: 'href' })).output).to.equal('/cart');
      const missing = await run('Get Attribute', { selector: '#l', attribute: 'title' });
      expect(missing).to.include({ status: 'FAIL', error: "Attribute 'title' not found in #l" });
    });

    it('Wait For Elements State waits for the state, and fails at its timeout', async () => {
      page('<div id="msg" hidden>Saved</div>');
      setTimeout(() => document.getElementById('msg').removeAttribute('hidden'), 40);
      const shown = await run('Wait For Elements State', { selector: '#msg', state: 'visible', timeout: 2000 });
      expect(shown.status).to.equal('PASS');
      const started = Date.now();
      const r = await run('Wait For Elements State', { selector: '#msg', state: 'detached', timeout: 120 });
      expect(Date.now() - started).to.be.at.least(110);
      expect(r.error).to.equal('Timeout 120 ms exceeded waiting for #msg to be detached');
      page('<input id="c" type="checkbox" checked>');
      expect((await run('Wait For Elements State', { selector: '#c', state: 'checked', timeout: 50 })).status).to.equal('PASS');
      expect((await run('Wait For Elements State', { selector: '#none', state: 'hidden', timeout: 50 })).status).to.equal('PASS');
    });
  });

  describe('observation', () => {
    it('Observe Page lists the visible interactive elements, collapsed, without a password', async () => {
      page(`<form id="login"><input id="user" name="user"><input id="pw" type="password" value="hunter2">
        <button>Save</button><button>Save</button><button hidden>Ghost</button></form>`);
      const r = await run('Observe Page');
      expect(r.status).to.equal('PASS');
      const out = JSON.parse(r.output);
      expect(out).to.include({ title: 'Orders', url: 'https://shop.test/orders', roots: 1 });
      expect(out.items.map((i) => [i.tag, i.aria_role, i.aria_name, i.n])).to.deep.equal([
        ['input', 'textbox', null, 1], ['input', 'textbox', null, 1], ['button', 'button', 'Save', 2],
      ]);
      expect(r.output).not.to.include('hunter2');
      expect(out.items[0].ancestors[0]).to.deep.equal({ tag: 'form', attributes: { id: 'login' } });
    });

    it('a region observes the elements inside every match, with their state', async () => {
      page('<form id="a"><input id="x" value="1"></form><form id="b"><input type="checkbox" checked></form>');
      const out = JSON.parse((await run('Observe Page', { region: 'form' })).output);
      expect(out.roots).to.equal(2);
      expect(out.items.map((i) => i.state)).to.deep.equal([{ value: '1' }, { checked: true }]);
    });

    it('Count Matches counts a selector against the last observation', async () => {
      page('<button>Save</button><button>Save</button><button disabled>Off</button>');
      testDom.reconfigure({ url: 'https://shop.test/other' }); // a page not observed yet
      expect((await run('Count Matches', { selector: 'button', item: 0 })).error).to.match(/Nothing was observed/);
      await run('Observe Page');
      const counts = JSON.parse((await run('Count Matches', { selector: 'text="Save"', item: 0 })).output);
      expect(counts).to.deep.equal({ total: 2, visible: 2, actionable: 2, hits: 2 });
      const all = JSON.parse((await run('Count Matches', { selector: 'button', item: 1 })).output);
      expect(all).to.deep.equal({ total: 3, visible: 3, actionable: 2, hits: 1 });
      expect((await run('Count Matches', { selector: 'getByRole("button")', item: 0 })).status).to.equal('FAIL');
    });
  });

  describe('the mark of the attached tab', () => {
    it('is drawn once, takes no clicks, is not observed, and goes on unmark', async () => {
      page('<button>Save</button>');
      session.mark('RoboScope: attached');
      session.mark('RoboScope: attached');
      const marks = document.querySelectorAll('roboscope-attached');
      expect(marks).to.have.length(1);
      expect(marks[0].getAttribute('style')).to.include('pointer-events: none');
      expect(marks[0].shadowRoot).to.equal(null); // closed: the page cannot style or read it
      const out = JSON.parse((await run('Observe Page')).output);
      expect(out.items).to.have.length(1);
      session.unmark();
      expect(document.querySelectorAll('roboscope-attached')).to.have.length(0);
    });
  });
});
