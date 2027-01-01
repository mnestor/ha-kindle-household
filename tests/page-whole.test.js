// The shelf page put together as the server does it, run with a stand-in for the browser: every view draws, and
// nothing a book, an author or a note says can become part of the page.
const test = require('node:test'), assert = require('node:assert/strict'), vm = require('node:vm'), path = require('node:path');
const { execFileSync } = require('node:child_process');

const APP = path.join(__dirname, '..', 'kindle_household');
const html = execFileSync('python3', ['-c', 'from shelves import pages; print(pages.template())'], { cwd: APP, encoding: 'utf8' });
const script = /<script>([^]*?)<\/script>/.exec(html)[1];

const book = (a, p, more) => ({ a, p, t: `Title ${a}`, au: 'Kim Author', d: '2026-02-03', st: 'P', ...more });
const row = (k, more) => ({ k, t: `Series ${k}`, au: 'Kim Author', last: '2026-02-03', have: 2, n: 4, hi: 2, onk: 0, readn: 0, books: [book(k + '1', 1), book(k + '2', 2, { st: 'A' })], pos: { 1: 'P', 2: 'A' },
  pre: { 4: 'July 18, 2027' }, it: { 3: ['B000000003', 'The third', null] }, gaps: [], g: 'Fantasy', cats: ['Fantasy'], sy: 'About it', st: 'next', nextb: { num: 3, asin: 'B000000003' }, by: ['ann'], ...more });
const DOC = {
  owner: 'ann', viewer: 'ann', readers: [{ id: 'ann', name: 'Ann', app: true }, { id: 'ben', name: 'Ben', app: true }], total: 9, exported: '2026-12-23', shared: false, hardcover: true, lost: [], dead: { B000000003: null },
  sync: { state: 'done', first: false, drawn: '' },
  series: [row('S'), row('C', { st: 'caught', n: 3, hi: 2, coming: { num: 3, date: 'July 18, 2027', asin: 'B000000004' }, pre: { 3: 'July 18, 2027' } }), row('P'), row('D'), row('F'), row('H'), row('G', { hi: 3, pos: { 1: 'P', 3: 'P' }, gaps: [2] }), row('U', { by: [], uf: true, had: true }), row('B', { by: ['ann', 'ben'] })],
  standalone: [book('X1', null, { sy: 'Alone', by: ['ann'], g: 'Crime' }), book('X2', null, { by: [], uf: true })], lent: { series: [], standalone: [book('L1', null, { st: 'A', by: ['ben'] })] },
  recs: [{ k: 'R1', t: 'Try this', au: 'Kim', s: 'A series', why: ['Series S'], r: 4.2, sy: 'Good', a: 'B000000009', img: null }],
};
const mine = { 'by:ann': true };
const MARKS = { S: mine, C: mine, G: mine, X1: mine, B: { ...mine, 'by:ben': true }, E: { 'by:ben': true }, L1: { 'by:ben': true }, P: { ...mine, status: 'paused', on: 1, stop: { b: 2, c: '7', d: '2026-03-04' } }, D: { ...mine, status: 'dropped', note: 'Not for me' }, F: { ...mine, status: 'finished', fin: [4, 4] }, H: { ...mine, hidden: true } };

function open(doc = DOC, marks = MARKS, search = '') {
  const made = new Map(), heard = {}, on = (name, work) => (heard[name] ||= []).push(work), nobody = new Set();
  const element = name => made.get(name) || made.set(name, new Proxy({ name, dataset: {}, style: { setProperty() {} }, elements: {}, attributes: [], options: [], selectedOptions: [{ textContent: '' }], value: '', innerHTML: '', textContent: '', hidden: false, open: false, scrollHeight: 0, clientHeight: 0, offsetHeight: 40,
    classList: { toggle: () => true, contains: () => false, add() {}, remove() {} }, addEventListener(what, work) { on(name + ' ' + what, work); }, querySelector: s => element(s), querySelectorAll: () => [], closest: () => null, matches: () => false,
    getBoundingClientRect: () => ({ top: 0, bottom: 50 }), showModal() { this.open = true; }, close() { this.open = false; }, getAttribute: () => null, setAttribute() {}, removeAttribute() {}, focus() {}, select() {}, scrollIntoView() {}, remove() {}, append() {}, appendChild() {}, contains: () => false, insertAdjacentHTML() {} }, {})).get(name);
  // Nothing of these is open or in front, and the first of a list only is there when a test says so.
  const none = /dialog\[open\]|^\.row\[|^#list \.row(?!-body)|current|:has\(/;
  const kept = new Map(), answer = body => ({ ok: true, status: 200, headers: { get: () => 'application/json' }, json: async () => body });
  const document = { ...element('document'), activeElement: element('body'), body: element('body'), documentElement: element('html'), visibilityState: 'visible', getElementById: id => id === 'data' ? { textContent: JSON.stringify(doc) } : element('#' + id),
    querySelector: s => none.test(s) ? null : element(s), querySelectorAll: () => [], createElement: element, addEventListener: on };
  const timers = [], world = { document, console, URLSearchParams, JSON, setTimeout: (work, ms) => timers.push({ work, ms }), clearTimeout() {}, setInterval: () => 0, clearInterval() {}, AbortController, CSS: { escape: s => s }, location: { search, pathname: '/' }, history: { replaceState() {} }, scrollY: 0, innerHeight: 800, scrollTo() {}, scrollBy() {},
    localStorage: { getItem: k => kept.get(k) ?? null, setItem: (k, v) => kept.set(k, v), removeItem: k => kept.delete(k) }, matchMedia: () => ({ matches: false, addEventListener() {} }), ResizeObserver: class { observe() {} }, addEventListener: on, requestAnimationFrame() {},
    fetch: async url => answer(/elsewhere/.test(url) ? { series: [row('E', { by: ['ben'] })], standalone: [] } : /state/.test(url) ? { overrides: marks, updatedAt: '2026-12-23T00:00:00Z' } : { state: 'idle', sync: doc.sync }) };
  world.window = world.top = world.parent = world;
  vm.runInNewContext(script, world);
  // What a click on something with this attribute does; its row is that of `key`.
  const press = (attribute, value, key) => heard.click.forEach(work => work({ detail: 1, preventDefault() {}, target: { ...element('pressed'), closest: s => s === `[data-${attribute}]` || s === attribute ? { ...element('pressed'), dataset: { [attribute]: value, of: key }, matches: () => false, closest: () => ({ dataset: { key } }) } : null } }));
  const change = (name, value) => heard[name + ' change'].forEach(work => work({ target: { value } }));
  return { page: made, press, change, timers, list: () => element('#list').innerHTML, sheet: () => element('#status').innerHTML, shown: () => [...made.values()].map(e => e.innerHTML).join('\n') };
}
const settled = () => new Promise(r => setImmediate(() => setImmediate(() => setImmediate(r))));

test('every view shows what belongs in it', async () => {
  const p = open(); await settled();
  const views = { all: 'Series S', next: 'Series S', borrow: 'Title L1', caught: 'Series C', soon: 'Series C', gaps: 'Series G', unfiled: 'Series U', recs: 'Try this', paused: 'Series P', finished: 'Series F', dropped: 'Series D', hidden: 'Series H', singles: 'Title X1', stats: 'Kim Author', shared: 'Series B', undecided: 'Series E' };
  const ids = [...p.page.get('#views').innerHTML.matchAll(/data-filter="([^"]+)"/g)].map(m => m[1]);
  for (const id of ids) { p.press('filter', id); if (views[id]) assert.ok(p.list().includes(views[id]), `${id}: ${p.list().slice(0, 200)}`); }
  assert.ok(Object.keys(views).filter(id => ids.includes(id)).length > 12, ids.join());
});
test('a row opens, and says where its reader stopped', async () => {
  const p = open(); await settled(); p.press('filter', 'paused'); assert.match(p.list(), /Stopped at <b>/);
  p.press('.row-head', '', 'P'); assert.match(p.list(), /class="row-body"[^]*The third[^]*Jul 18, 2027/);
  p.press('status', 'P'); assert.match(p.sheet(), /Series P[^]*aria-pressed="true">Paused/);
});
test('what was done is said for a while, and then no longer covers the page', async () => {
  const p = open(); await settled(); p.press('filter', 'unfiled'); p.press('who', 'mine', 'U'); const bar = p.page.get('#done-bar');
  assert.equal(bar.hidden, false); assert.match(p.page.get('#done-text').textContent, /Series U/);
  const gone = p.timers.filter(t => t.ms === 10000).pop(); gone.work(); assert.equal(bar.hidden, true);
  p.press('who', 'later', 'U'); assert.equal(bar.hidden, false); p.press('#done-close', ''); assert.equal(bar.hidden, true);
});
test('one name for one thing, and who has it apart from who read it', async () => {
  const p = open(); await settled(); p.press('filter', 'paused'); p.press('.row-head', '', 'P');
  assert.match(p.list(), /Whose it is: yours/); assert.doesNotMatch(p.shown(), /Read by/);
  assert.match(p.list(), /aria-label="Books: [^"]*read 1/); assert.doesNotMatch(html, /for good/);
});
test('what is ticked is called by its name', async () => {
  const p = open(); await settled(); p.press('filter', 'paused'); p.press('#select');
  assert.match(p.list(), /data-pick="P"[^>]*aria-label="Select Series P"/);
});
test('the card shows that it has the focus', () => {
  assert.match(html, /\.sorter-stage:focus-visible \{[^}]*outline: 2px/); assert.doesNotMatch(html, /\.sorter-stage:focus \{ outline: none/);
});
test('where somebody stopped is asked in the same words for a series and a single book', async () => {
  const p = open(); await settled(); p.press('filter', 'all');
  p.press('.row-head', '', 'S'); assert.match(p.list(), /Stopped in book<[^]*Stopped at chapter</);
  p.press('filter', 'single'); p.press('.row-head', '', 'X1'); assert.match(p.list(), /Stopped at chapter</);
});
test('no text is smaller than the smallest size of DESIGN.md', () => {
  const sizes = [...html.matchAll(/font-size: ([\d.]+)px/g)].map(m => Number(m[1])); assert.ok(sizes.length > 50); assert.ok(Math.min(...sizes) >= 12, String(Math.min(...sizes)));
});
test('nothing a book says becomes part of the page', async () => {
  const BAD = '"\'><img src=q onerror=x>', fixed = new Set(['k', 'a', 'st', 'by', 'bd', 'owner', 'viewer', 'id', 'state', 'drawn', 'd', 'last', 'exported', 'status', 'asin']);
  const spoil = (x, key) => Array.isArray(x) ? fixed.has(key) ? x : x.map(v => spoil(v, key)) : x && typeof x === 'object' ? Object.fromEntries(Object.entries(x).map(([k, v]) => [k, spoil(v, k)])) : typeof x === 'string' && !fixed.has(key) ? x + BAD : x;
  const p = open({ ...spoil(DOC), dead: DOC.dead }, spoil(MARKS)); await settled();
  for (const [, id] of p.page.get('#views').innerHTML.matchAll(/data-filter="([^"]+)"/g)) {
    p.press('filter', id); assert.doesNotMatch(p.shown(), /<img src=q/, id);
    for (const k of ['S', 'C', 'P', 'G', 'X1']) { p.press('.row-head', '', k); p.press('status', k); assert.doesNotMatch(p.shown(), /<img src=q/, `${id}, ${k}`); }
  }
});
test('a rating is given with a star, shows on the row, and the same star takes it away', async () => {
  const p = open(); await settled(); p.press('filter', 'next');
  p.press('stars', '4', 'S'); assert.match(p.list(), /aria-label="4 of 5 stars">★★★★☆/); assert.match(p.page.get('#done-text').textContent, /Series S: 4 of 5 stars/);
  p.press('.row-head', '', 'S'); assert.match(p.list(), /data-stars="4" data-of="S" aria-pressed="true"/);
  p.press('stars', '4', 'S'); assert.doesNotMatch(p.list(), /class="rated"/); assert.match(p.page.get('#done-text').textContent, /rating removed/);
});
test('books are narrowed to those owned or those from Kindle Unlimited, and a series with both is under each', async () => {
  const p = open(); await settled(); p.press('filter', 'single');
  p.change('#got', 'ku'); assert.doesNotMatch(p.list(), /Title X1/); assert.equal(p.page.get('#clear').textContent, 'Clear got by: Kindle Unlimited');
  p.change('#got', 'own'); assert.match(p.list(), /Title X1/);
  p.press('filter', 'next'); assert.match(p.list(), /Series S/); p.change('#got', 'ku'); assert.match(p.list(), /Series S/);
  p.change('#genre', 'Fantasy'); assert.equal(p.page.get('#clear').textContent, 'Clear genre and got by');
});
test('a printed book is its own way to have it, opens on Hardcover, and is never said to be gone from Amazon', async () => {
  const doc = { ...DOC, dead: { ...DOC.dead, 'hc-5': 'two' }, standalone: [...DOC.standalone, book('hc-5', null, { t: 'On paper', ph: 1, bd: 'H', by: ['ann'] })] };
  const p = open(doc, { ...MARKS, 'hc-5': mine }); await settled(); p.press('filter', 'single');
  p.change('#got', 'print'); assert.match(p.list(), /On paper/); assert.doesNotMatch(p.list(), /Title X1/); assert.match(p.list(), /print/);
  p.change('#got', 'own'); assert.doesNotMatch(p.list(), /On paper/);
  p.change('#got', ''); p.press('.row-head', '', 'hc-5');
  assert.match(p.shown(), /hardcover\.app\/books\/two/); assert.doesNotMatch(p.shown(), /no longer on Amazon/);
});
test('the Settings page is put together from parts that fit', () => {
  const settings = execFileSync('python3', ['-c', "from shelves import pages; print(pages.template('settings'))"], { cwd: APP, encoding: 'utf8' });
  assert.doesNotMatch(settings, /__(PAGE|SHELF)_/); assert.doesNotMatch(html, /__(PAGE|SHELF)_/);
  new vm.Script(/<script>([^]*?)<\/script>/.exec(settings)[1]);   // a name declared twice would stop here
});
