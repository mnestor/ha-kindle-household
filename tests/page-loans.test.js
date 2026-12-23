const test = require('node:test'), assert = require('node:assert/strict');
const { loansOf } = require('../kindle_household/shelves/page/page-loans.js');

const book = (a, d, more) => ({ a, t: 'Title ' + a, st: 'A', d, ...more });
const item = (k, books, v, more) => ({ s: { k, t: 'Series ' + k, au: 'An Author', books, ...more }, v: { kind: 'borrow', own: 'ann', ...v } });
const see = (items, more) => loansOf(items, { q: '', genre: '', genreOf: s => s.g || '', isRead: (s, v, b) => !!b.read, other: 'Ben', ...more }).map(g => [g.label, g.rows.map(r => r.b.a)]);

test('every borrowed book, what is done with first, the other reader last', () => {
  assert.deepEqual(see([
    item('BENS', [book('h', '2026-01-01', { read: 1 })], { kind: 'undecided', own: 'ben', notMine: true }),
    item('NOT', [book('o', '2026-01-04')], { kind: 'ignored', own: '' }),
    item('NEW', [book('n', '2026-01-01')], { kind: 'unfiled', own: '', unfiled: true }),
    item('MINE', [book('m2', '2026-03-01'), book('m1', '2026-02-01'), book('done', '2026-04-01', { read: 1 }), book('bought', '2026-01-01', { st: 'P' })]),
    item('STOP', [book('p', '2026-01-15')], { kind: 'paused' }),
    item('FIN', [book('f', '2026-01-01')], { kind: 'finished' }), item('DROP', [book('d', '2026-01-02')], { kind: 'dropped' }), item('HIDE', [book('i', '2026-01-03')], { kind: 'hidden', hidden: true }),
  ]), [['Done with', ['f', 'd', 'i', 'o', 'done']], ['Not finished', ['p', 'm1', 'm2']], ['Nobody’s yet', ['n']], ['Ben’s', ['h']]]);
});
test('search and genre narrow it, and a book is there once', () => {
  const items = [item('A', [book('x', '1')], {}, { g: 'LitRPG' }), item('B', [book('x', '1'), book('y', '2')], {}, { g: 'DIY' })];
  assert.deepEqual(see(items), [['Not finished', ['x', 'y']]]);
  assert.deepEqual(see(items, { genre: 'DIY' }), [['Not finished', ['x', 'y']]]);
  assert.deepEqual(see(items, { q: 'title Y' }), [['Not finished', ['y']]]);
  assert.deepEqual(see(items, { q: 'series a' }), [['Not finished', ['x']]]);
  assert.deepEqual(see(items, { q: 'nothing' }), []);
});
