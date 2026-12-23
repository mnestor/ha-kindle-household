const test = require('node:test');
const assert = require('node:assert/strict');
const { finishedAt, newSince } = require('../kindle_household/shelves/page/page-finished.js');

test('finishing notes what is out and what is announced', () => {
  assert.deepEqual(finishedAt({ n: 5, hi: 5, pre: {} }), [5, 5]);
  assert.deepEqual(finishedAt({ n: 6, hi: 5, pre: { 6: 'May 1, 2027' } }), [5, 6]);
  assert.deepEqual(finishedAt({ n: 10, hi: 3 }), [10, 10]);   // out, but not in the library
  assert.deepEqual(finishedAt({ hi: 2.5 }), [2.5, 2.5]);
  assert.deepEqual(finishedAt({}), [0, 0]);
});
test('it comes back for a book that was announced since, and again when that one is out', () => {
  assert.equal(newSince({ n: 5, hi: 5 }, [5, 5]), null);
  const announced = { n: 6, hi: 5, pre: { 6: 'May 1, 2027' } };
  assert.deepEqual(newSince(announced, [5, 5]), { num: 6, out: false });
  assert.equal(newSince(announced, finishedAt(announced)), null);
  assert.deepEqual(newSince({ n: 6, hi: 5, pre: {} }, finishedAt(announced)), { num: 6, out: true });
});
test('it stays after the new book is in the library, until it is finished again', () => {
  const s = { n: 7, hi: 7 };
  assert.deepEqual(newSince(s, [5, 5]), { num: 6, out: true });
  assert.equal(newSince(s, finishedAt(s)), null);
});
test('finished before this was noted: counted from the highest book in the library', () => {
  assert.equal(newSince({ n: 12, hi: 12 }, undefined), null);
  assert.deepEqual(newSince({ n: 13, hi: 12 }, undefined), { num: 13, out: true });
});
