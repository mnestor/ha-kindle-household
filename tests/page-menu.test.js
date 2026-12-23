const test = require('node:test'), assert = require('node:assert/strict');
const { menuGroups, menuCounts, unknownViews, viewName, emptyText, menuHtml } = require('../kindle_household/shelves/page/page-menu.js');
const { seriesMatches, bookMatches } = require('../kindle_household/shelves/page/page-items.js');

const ann = { me: 'ann', second: { id: 'ben', name: 'Ben' }, other: 'Ben' }, ben = { me: 'ben', second: { id: 'ben', name: 'Ben' }, other: 'Ann' }, alone = { me: 'ann' };
const ids = who => menuGroups(who).flatMap(g => g.views.map(v => v.id));
const matches = (s, v, asked) => (s.book ? bookMatches(s.book, v, asked) : seriesMatches(s, v, asked));
const series = (k, kind, v, more) => ({ s: { k, t: k, au: '', books: [], hi: 1, have: 1, n: 1, ...more }, v: { kind, own: 'ann', marks: new Set(), ...v } });

test('every view is there once, and those about two people only with two', () => {
  assert.deepEqual(ids(alone), ['all', 'next', 'borrow', 'caught', 'soon', 'started', 'gaps', 'unfiled', 'recs', 'paused', 'finished', 'dropped', 'hidden', 'single', 'stats']);
  assert.deepEqual(ids(ann).filter(x => !ids(alone).includes(x)), ['shared', 'notmine']);
  assert.deepEqual(ids(ben).filter(x => !ids(alone).includes(x)), ['kindle', 'shared', 'notmine']);   // the devices of the second reader, on their own shelf
  assert.equal(new Set(ids(ben)).size, ids(ben).length);
});
test('a view is called the same in the menu and above the list', () => {
  const groups = menuGroups(ann);
  assert.deepEqual(['all', 'gaps', 'notmine', 'norecs'].map(f => viewName(groups, f)), ['Reading', 'Missing books', 'Marked Ben’s', 'Dismissed']);
  for (const g of menuGroups(ben)) for (const v of g.views) if (v.id !== 'stats') assert.ok(emptyText(v.id, 'Ann').length > 10, v.id);
});
test('a count is the number of rows the view shows, whatever is searched for', () => {
  const items = [series('A', 'next', {}, { n: 3 }), series('B', 'caught', { coming: { num: 2 } }), series('C', 'paused'), series('D', 'finished'), series('E', 'hidden', { hidden: true }), series('F', 'unfiled', { own: '', unfiled: true }),
    series('G', 'next', {}, { hi: 4, have: 3, gaps: [2], n: 5 }), { s: { k: 'X', t: 'X', au: '', book: { a: 'X', t: 'X', au: '' } }, v: { kind: 'book', own: 'ann' } }];
  const n = menuCounts(menuGroups(ann), { items, matches, loans: 12, recs: 30 });
  assert.deepEqual(n, { all: 4, next: 2, borrow: 12, caught: 1, soon: 1, started: 1, gaps: 1, unfiled: 1, recs: 30, paused: 1, finished: 1, dropped: 0, hidden: 1, shared: 0, notmine: 0, single: 1 });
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
  const [, name] = read('tracker.template.html').match(/\$\('#menu'\)\.classList\.add\('([\w-]+)'\)/), uses = read('tracker.css').match(new RegExp(`\\S*\\.${name}(?![\\w-])`, 'g'));
  assert.ok(uses.length); for (const use of uses) assert.match(use, new RegExp(`\\.menu\\.${name}`));
});
test('a name cannot bring markup into the menu', () => {
  const html = menuHtml(menuGroups({ ...ann, other: '<b>x' }), s => s.replace(/</g, '&lt;'));
  assert.ok(!html.includes('<b>x') && html.includes('data-filter="stats"'));
});
