const test = require('node:test'), assert = require('node:assert/strict');
const { menuGroups, menuCounts, unknownViews, viewName, emptyText, menuHtml, shelfLink, askedView, placesHtml, keptMenu, keepMenu } = require('../kindle_household/shelves/page/page-menu.js');
const { seriesMatches, bookMatches } = require('../kindle_household/shelves/page/page-items.js');

const ann = { me: 'ann', second: { id: 'ben', name: 'Ben' }, other: 'Ben' }, ben = { me: 'ben', second: { id: 'ben', name: 'Ben' }, other: 'Ann' }, alone = { me: 'ann' };
const ids = who => menuGroups(who).flatMap(g => g.views.map(v => v.id));
const matches = (s, v, asked) => (s.book ? bookMatches(s.book, v, asked) : seriesMatches(s, v, asked));
const series = (k, kind, v, more) => ({ s: { k, t: k, au: '', books: [], hi: 1, have: 1, n: 1, ...more }, v: { kind, own: 'ann', marks: new Set(), ...v } });

test('every view is there once, and those about two people only with two', () => {
  assert.deepEqual(ids(alone), ['all', 'next', 'borrow', 'caught', 'soon', 'started', 'gaps', 'unfiled', 'recs', 'paused', 'finished', 'dropped', 'hidden', 'ignored', 'single', 'stats']);
  assert.deepEqual(ids(ann).filter(x => !ids(alone).includes(x)), ['undecided', 'shared']);
  assert.deepEqual(ids(ben).filter(x => !ids(alone).includes(x)), ['kindle', 'undecided', 'shared']);   // the devices of the second reader, on their own shelf
  assert.equal(new Set(ids(ben)).size, ids(ben).length);
});
test('what somebody has not answered yet is under To sort, and nobody else sees it', () => {
  assert.deepEqual(menuGroups(ann).find(g => g.name === 'To sort').views.map(v => v.name), ['Nobody’s yet', 'Undecided', 'You might like']);
  const looking = ids({ ...ann, looking: true });
  assert.deepEqual(ids(ann).filter(x => !looking.includes(x)), ['unfiled', 'undecided', 'recs', 'ignored']);
  assert.ok(menuGroups({ ...ann, looking: true }).every(g => g.views.length));
});
test('a view is called the same in the menu and above the list', () => {
  const groups = menuGroups(ann);
  assert.deepEqual(['all', 'gaps', 'shared', 'norecs'].map(f => viewName(groups, f)), ['Reading', 'Missing books', 'Ben reads too', 'Dismissed']);
  for (const g of menuGroups(ben)) for (const v of g.views) if (v.id !== 'stats') assert.ok(emptyText(v.id, 'Ann').length > 10, v.id);
});
test('a count is the number of rows the view shows, whatever is searched for', () => {
  const items = [series('A', 'next', {}, { n: 3 }), series('B', 'caught', { coming: { num: 2 } }), series('C', 'paused'), series('D', 'finished'), series('E', 'hidden', { hidden: true }), series('F', 'unfiled', { own: '', apart: 'unfiled' }), series('H', 'undecided', { own: 'ben', apart: 'undecided' }),
    series('G', 'next', {}, { hi: 4, have: 3, gaps: [2], n: 5 }), { s: { k: 'X', t: 'X', au: '', book: { a: 'X', t: 'X', au: '' } }, v: { kind: 'book', own: 'ann' } }];
  const n = menuCounts(menuGroups(ann), { items, matches, loans: 12, recs: 30 });
  assert.deepEqual(n, { all: 4, next: 2, borrow: 12, caught: 1, soon: 1, started: 1, gaps: 1, unfiled: 1, undecided: 1, recs: 30, paused: 1, finished: 1, dropped: 0, hidden: 1, ignored: 0, shared: 0, single: 1 });
});
test('a number that is not known yet is not given', () => {
  const groups = menuGroups(ben);
  assert.deepEqual(unknownViews(groups, ''), []);
  assert.deepEqual(unknownViews(groups, 'next'), ['next', 'caught', 'soon', 'started', 'recs']);
  assert.deepEqual(unknownViews(groups, 'all'), ids(ben).filter(x => x !== 'stats'));
});
test('no other rule reaches the menu through the class that opens it', () => {
  // It once shared one with a series' title, whose ::after covers a whole row: it covered the menu, and no tap got through.
  const read = f => require('node:fs').readFileSync(`${__dirname}/../kindle_household/shelves/page/${f}`, 'utf8');
  const [, name] = read('page-drawer.js').match(/\$\('#menu'\)\.classList\.add\('([\w-]+)'\)/), uses = read('tracker.css').match(new RegExp(`\\S*\\.${name}(?![\\w-])`, 'g'));
  assert.ok(uses.length); for (const use of uses) assert.match(use, new RegExp(`\\.menu\\.${name}`));
});
test('from Settings every view is a link to it, on the shelf the menu is about', () => {
  const at = (shelf, viewer) => menuHtml(menuGroups(ann), s => s, view => shelfLink({ shelf, viewer, view }));
  assert.ok(at('ann', 'ann').includes('<a class="view" href="./?view=next"') && !at('ann', 'ann').includes('<button'));
  assert.ok(at('ben', 'ann').includes('href="./?shelf=ben&amp;view=next"'));
  assert.equal(shelfLink({ shelf: 'ann', viewer: 'ann' }), './');
  assert.equal(shelfLink({ shelf: 'b n', viewer: 'ann', help: 1 }), './?shelf=b+n&help=1');
});
test('an address opens only a view that is in the menu', () => {
  const groups = menuGroups(alone);
  assert.deepEqual(['?view=next', '?shelf=ann&view=stats', '?view=shared', '?view=%3Cb%3E', ''].map(s => askedView(s, groups)), ['next', 'stats', null, null, null]);
});
test('the shelves to choose from: none with one reader, and names are only text', () => {
  const readers = [{ id: 'ann', name: 'Ann' }, { id: 'ben', name: '<b>' }], esc = s => s.replace(/</g, '&lt;');
  assert.equal(placesHtml(readers.slice(0, 1), { shelf: 'ann', viewer: 'ann' }, esc), '');
  assert.equal(placesHtml(readers, { shelf: 'ben', viewer: 'ann' }, esc), '<select id="shelf-pick" aria-label="Whose shelf"><option value="./">My shelf</option><option value="./?shelf=ben" selected>&lt;b>’s shelf</option></select>');
  assert.match(placesHtml(readers, { shelf: 'ben', viewer: 'ben' }, esc), /^<select[^>]*><option value=".\/" selected>My shelf<\/option><option value=".\/\?shelf=ann">Ann’s shelf/);   // one's own comes first
});
test('without a Hardcover token nothing promises suggestions', () => {
  assert.match(emptyText('recs', 'Ben', true), /after the weekly sync/);
  assert.match(emptyText('recs', 'Ben', false), /Hardcover[^]*Settings/); assert.doesNotMatch(emptyText('recs', 'Ben', false), /weekly sync/);
});
test('the numbers of a shelf are kept for Settings, each shelf its own', () => {
  const had = {}, storage = { getItem: k => had[k] ?? null, setItem: (k, v) => { had[k] = v; } };
  assert.deepEqual(keptMenu(storage, 'ann'), { n: {} });
  keepMenu(storage, 'ann', { n: { next: '3' }, series: '9' });
  assert.deepEqual([keptMenu(storage, 'ann').n.next, keptMenu(storage, 'ben')], ['3', { n: {} }]);
  assert.deepEqual(keptMenu({ getItem: () => '{broken' }, 'ann'), { n: {} });
  keepMenu({ getItem: () => null, setItem: () => { throw new Error('full'); } }, 'ann', {});   // a browser that keeps nothing
});
test('a name cannot bring markup into the menu', () => {
  const html = menuHtml(menuGroups({ ...ann, other: '<b>x' }), s => s.replace(/</g, '&lt;'));
  assert.ok(!html.includes('<b>x') && html.includes('data-filter="stats"'));
});
