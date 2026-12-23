const test = require('node:test'), assert = require('node:assert/strict');
const { statsOf, statsHtml } = require('../kindle_household/shelves/page/page-stats.js');

const item = (v, more) => ({ s: { k: 'S', t: 'S', au: 'Kim Vale; Someone', g: 'LitRPG', hi: 3, books: [], ...more }, v: { kind: 'next', own: 'ann', marks: new Set(), asins: new Set(), readThrough: null, ...v } });
const book = (v, more) => ({ s: { k: 'B', t: 'B', au: 'Lee Marsh', g: 'DIY', book: { a: 'B' }, books: [{ a: 'B' }], ...more }, v: { kind: 'book', own: 'ann', read: false, ...v } });
const isRead = (s, v, b) => !!b.read || (s.book ? v.read : v.asins.has(b.a));
const see = items => statsOf(items, { me: 'ann', genreOf: s => s.g, isRead });

test('books read are counted once, however they were marked', () => {
  assert.equal(see([item({ readThrough: 3, marks: new Set([2, 5]) }, { books: [{ a: 'x', p: 3, read: 1 }, { a: 'y', p: 7, read: 1 }] })]).read, 5);   // 1, 2, 3, 5 and 7
  assert.equal(see([item({ asins: new Set(['x']) }, { books: [{ a: 'x' }, { a: 'y' }] })]).read, 1);
  assert.equal(see([book({ read: true }), book({})]).read, 1);
});
test('what is marked finished was read, up to the latest book in the library', () => {
  assert.equal(see([item({ kind: 'finished' }, { books: [{ a: 'x', p: 1 }, { a: 'y', p: 3 }] })]).read, 3);
  assert.equal(see([item({ kind: 'finished' }, { hi: null, books: [{ a: 'x' }, { a: 'y' }] })]).read, 2);
  assert.equal(see([book({ kind: 'finished' })]).read, 1);
});
test('only what this reader reads counts, put away or not', () => {
  const got = see([item({ readThrough: 2 }), item({ kind: 'paused', own: 'both', readThrough: 1 }), item({ kind: 'dropped', readThrough: 1 }), item({ own: 'ben', readThrough: 9 }), item({ own: '', readThrough: 9 })]);
  assert.deepEqual([got.read, got.series, got.finished, got.dropped, got.singles], [4, 3, 0, 1, 0]);
});
test('genres and authors, most read first', () => {
  const got = see([item({ readThrough: 2 }), item({ readThrough: 2 }, { au: 'kim vale' }), book({ read: true }), book({}, { g: '', au: '' })]);
  assert.deepEqual(got.genres, [{ name: 'LitRPG', rows: 2, read: 4 }, { name: 'DIY', rows: 1, read: 1 }, { name: 'No genre', rows: 1, read: 0 }]);
  assert.deepEqual(got.authors, [{ name: 'Kim Vale', rows: 2, read: 4 }, { name: 'Lee Marsh', rows: 1, read: 1 }]);
});
test('a long table shows the first rows until all are asked for', () => {
  const d = see(Array.from({ length: 20 }, (_, i) => item({ readThrough: 1 }, { au: `Writer ${i}`, g: 'LitRPG' }))), rows = all => statsHtml(d, { titles: 5, esc: String, all }).split('<td>Writer').length - 1;
  assert.equal(rows(new Set()), 15); assert.equal(rows(new Set(['Authors'])), 20);
  assert.match(statsHtml(d, { titles: 5, esc: String, all: new Set() }), /data-all="Authors"[^>]*>Show all 20/);
});
test('an empty shelf says so, and names cannot bring markup', () => {
  const esc = s => String(s).replace(/</g, '&lt;');
  assert.ok(statsHtml(see([]), { titles: 5, esc, all: new Set() }).includes('Nothing is filed'));
  assert.ok(!statsHtml(see([item({ readThrough: 1 }, { g: '<b>' })]), { titles: 5, esc, all: new Set() }).includes('<b>'));
});
