const test = require('node:test');
const assert = require('node:assert/strict');
const { createQueue, swipeSide } = require('../kindle_household/shelves/page/page-sort.js');

const queueOf = (keys, limit) => { const filed = new Set(); return { filed, q: createQueue(keys, k => !filed.has(k), limit) }; };

test('one item after the other, and skipped ones can be gone through again', () => {
  const { q, filed } = queueOf(['a', 'b', 'c']);
  assert.deepEqual([q.key, q.place, q.total], ['a', 1, 3]);
  q.step(true); filed.add('a');
  q.step(false);
  assert.deepEqual([q.key, q.place], ['c', 3]);
  q.step(true); filed.add('c');
  assert.deepEqual([q.key, q.skipped], [undefined, ['b']]);
});
test('something filed on another device in the meantime does not come up', () => {
  const { q, filed } = queueOf(['a', 'b', 'c']);
  filed.add('b'); q.step(false);
  assert.equal(q.key, 'c');
});
test('back returns to the item before, and says whether a change has to be undone', () => {
  const { q, filed } = queueOf(['a', 'b', 'c']);
  assert.equal(q.back(), null);
  q.step(true); filed.add('a'); q.step(false);
  assert.deepEqual([q.back(), q.key], [{ changed: false }, 'b']);
  const last = q.back(); filed.delete('a');
  assert.deepEqual([last, q.key, q.canGoBack], [{ changed: true }, 'a', false]);
});
test('back reaches no further than Undo does', () => {
  const { q } = queueOf(['a', 'b', 'c'], 1);
  q.step(false); q.step(false); q.back();
  assert.deepEqual([q.key, q.canGoBack], ['b', false]);
});
test('a swipe counts when it is long or quick, and sideways', () => {
  const side = (dx, dy, ms) => swipeSide({ dx, dy, ms, width: 375 });
  assert.deepEqual([side(120, 10, 600), side(-120, 10, 600)], ['right', 'left']);
  assert.equal(side(60, 5, 600), null);      // slow and short: let go to think again
  assert.equal(side(60, 5, 80), 'right');    // a flick
  assert.equal(side(20, 0, 10), null);       // a tap that slipped
  assert.equal(side(120, 110, 300), null);   // neither sideways nor up
});
test('a swipe goes up or down too', () => {
  const side = (dx, dy, ms) => swipeSide({ dx, dy, ms, width: 375 });
  assert.deepEqual([side(10, -120, 600), side(5, -60, 80), side(0, -40, 600)], ['up', 'up', null]);
  assert.equal(side(0, 200, 100), 'down');
});
test('looking through a list starts at the row pressed and goes both ways, past what is filed', () => {
  const q = createQueue(['a', 'b', 'c'], () => false, 20, 1);
  assert.equal(q.key, 'b');
  q.go(-1); q.go(-1);
  assert.equal(q.key, 'a');
  q.go(1); q.go(1); q.go(1); q.go(1);
  assert.equal(q.key, undefined);
  q.go(-1);
  assert.deepEqual([q.key, q.canGoBack], ['c', false]);
});
test('a change that stays on the item is what back undoes, wherever one has gone since', () => {
  const q = createQueue(['a', 'b', 'c'], () => true);
  q.stay(); q.go(1); q.go(1);
  assert.deepEqual([q.back(), q.key, q.skipped], [{ changed: true }, 'a', []]);
});
