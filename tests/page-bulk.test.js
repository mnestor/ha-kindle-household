const test = require('node:test');
const assert = require('node:assert/strict');
const { bulkChanges, tickedInView, withEditions } = require('../kindle_household/shelves/page/page-bulk.js');
const { createMarks } = require('../kindle_household/shelves/page/page-marks.js');

const kindOf = k => ({ U: 'unfiled', B: 'book', N: 'unfiled book' })[k[0]] || 'series';
const readers = (k, { add, remove }) => k === 'S9' ? null : { [k]: Object.fromEntries([...(add || []).map(p => ['by:' + p, true]), ...(remove || []).map(p => ['by:' + p, null])]) };
const run = (keys, action) => bulkChanges({ keys, action, kindOf, readers, me: 'ann', them: 'ben' });

test('a key changes only ticked rows that can be seen, in the order shown', () => {
  assert.deepEqual(tickedInView(new Set(['S3', 'S1', 'S9']), ['S1', 'S2', 'S3']), ['S1', 'S3']);
  assert.deepEqual(tickedInView(new Set(['S9']), ['S1']), []);
});
test('these are Ben\'s: adds Ben to series and single books', () => {
  assert.deepEqual(run(['S1', 'U1', 'B1'], 'theirs'), { changes: { S1: { 'by:ben': true }, U1: { 'by:ben': true }, B1: { 'by:ben': true } }, skipped: 0 });
});
test('adding and taking off are about one person, and what is so already is counted apart', () => {
  assert.deepEqual(run(['S1', 'S9'], 'both'), { changes: { S1: { 'by:ann': true, 'by:ben': true } }, skipped: 1 });
  assert.deepEqual(run(['S1'], 'notmine').changes, { S1: { 'by:ann': null } });
  assert.deepEqual(run(['S1'], 'nottheirs').changes, { S1: { 'by:ben': null } });
});
test('not reading these any more: leaves the readers alone', () => {
  assert.deepEqual(run(['S1', 'S2'], 'dropped'), { changes: { S1: { status: 'dropped' }, S2: { status: 'dropped' } }, skipped: 0 });
});
test('single books can be finished and dropped, which files the unfiled ones; pausing is for series', () => {
  assert.deepEqual(run(['B1', 'N1'], 'finished'), { changes: { B1: { status: 'finished' }, N1: { status: 'finished', 'by:ann': true } }, skipped: 0 });
  assert.deepEqual(run(['B1', 'N1'], 'dropped').changes, { B1: { status: 'dropped' }, N1: { status: 'dropped', 'by:ann': true } });
  assert.deepEqual(run(['B1', 'N1'], 'auto-status').changes, { B1: { status: null }, N1: { status: null } });
  assert.deepEqual(run(['N1'], 'hide').changes, { N1: { hidden: true } });
  assert.deepEqual(Object.keys(bulkChanges({ keys: ['N1', 'S1'], action: 'place', kindOf, me: 'ann', them: 'ben', placeIn: () => ({ s: 'X', n: null }) }).changes), ['N1']);
});
test('a status files an unfiled series as mine and pausing skips single books', () => {
  assert.deepEqual(run(['U1', 'B1'], 'paused'), { changes: { U1: { status: 'paused', 'by:ann': true } }, skipped: 1 });
});
test('automatic and unhide clear the field, without filing anything', () => {
  assert.deepEqual(run(['S1', 'U1'], 'auto-status').changes, { S1: { status: null }, U1: { status: null } });
  assert.deepEqual(run(['S1', 'U1'], 'unhide').changes, { S1: { hidden: null }, U1: { hidden: null } });
  assert.deepEqual(run(['U1'], 'hide').changes, { U1: { hidden: true, 'by:ann': true } });
});
test('single books can be hidden and shown again, which does not file them', () => {
  assert.deepEqual(run(['B1', 'S1'], 'hide'), { changes: { B1: { hidden: true }, S1: { hidden: true } }, skipped: 0 });
  assert.deepEqual(run(['B1'], 'unhide'), { changes: { B1: { hidden: null } }, skipped: 0 });
});
test('several single books go into one series, each with its own number; series are skipped', () => {
  const placeIn = k => ({ s: 'Black & Decker', n: k === 'B2' ? 2 : null });
  assert.deepEqual(bulkChanges({ keys: ['B1', 'B2', 'S1', 'U1'], action: 'place', kindOf, me: 'ann', them: 'ben', placeIn }),
    { changes: { B1: { in: { s: 'Black & Decker', n: null } }, B2: { in: { s: 'Black & Decker', n: 2 } } }, skipped: 2 });
});
test('finished notes how far each series was', () => {
  const finishedAt = k => k === 'S1' ? [5, 6] : [2, 2];
  assert.deepEqual(bulkChanges({ keys: ['S1', 'U1', 'B1'], action: 'finished', kindOf, me: 'ann', them: 'ben', finishedAt }),
    { changes: { S1: { status: 'finished', fin: [5, 6] }, U1: { status: 'finished', fin: [2, 2], 'by:ann': true }, B1: { status: 'finished' } }, skipped: 0 });
});
test('an unknown action is refused', () => assert.throws(() => run(['S1'], 'constructor')));

test('undo puts back exactly what was there, and leaves other fields alone', () => {
  const store = createMarks({ shelf: 'ann', storage: { getItem: () => null, setItem() {} }, send: async () => ({}) });
  store.change({ A: { status: 'paused', note: 'x' } });
  const undo = store.change({ A: { status: 'dropped' }, B: { status: 'dropped', 'by:ann': true }, C: { hidden: null } });
  assert.deepEqual(store.overrides, { A: { status: 'dropped', note: 'x' }, B: { status: 'dropped', 'by:ann': true } });
  store.change({ A: { genre: 'LitRPG' } });
  store.change(undo);
  assert.deepEqual(store.overrides, { A: { status: 'paused', note: 'x', genre: 'LitRPG' } });
});
test('what is said about a book goes for its other editions too', () => {
  const books = [{ a: 'BK', also: ['162'] }, { a: 'B2' }];
  assert.deepEqual(withEditions({ BK: { 'by:ann': true }, B2: { 'by:ben': true }, S1: { status: 'dropped' } }, books),
    { BK: { 'by:ann': true }, 162: { 'by:ann': true }, B2: { 'by:ben': true }, S1: { status: 'dropped' } });
});
