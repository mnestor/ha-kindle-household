const { test } = require('node:test'), assert = require('node:assert');
const { placeText, placeIn, pausedAt } = require('../kindle_household/shelves/page/page-place.js');

test('a percentage where the series tells how long the book is, else roughly how far', () => {
  assert.equal(placeText({ l: 4948, pc: 85, sure: 1 }), 'location 4948, about 85%');
  assert.deepEqual([3, 25, 50, 75, 95].map(pc => placeText({ l: 9, pc })), ['just started', 'about a quarter in', 'about halfway', 'about three quarters in', 'near the end'].map(t => 'location 9, ' + t));
  assert.equal(placeText({ l: 79 }), 'location 79');
});
const books = [{ a: 'a1', p: 1, at: { l: 9, d: '2026-12-01' } }, { a: 'a2', p: 2, at: { l: 20, d: '2026-12-20' } }, { a: 'a3', p: 3, at: { l: 1 } }, { a: 'a4', p: 4 }];
test('the book read last is the one they are in', () => {
  assert.equal(placeIn(books, () => false).a, 'a2');
  assert.equal(placeIn(books, b => b.p <= 2).a, 'a3');
  assert.equal(placeIn(books, () => true), null);
  assert.equal(placeIn([{ a: 'x', p: 1, at: { l: 5 } }, { a: 'y', p: 2, at: { l: 5 } }], () => false).a, 'y');
});
test('pausing notes the place, unless somebody noted one', () => {
  const at = k => k === 'S' ? { b: 2, c: 'location 20' } : null, none = () => null;
  assert.deepEqual(pausedAt({ S: { status: 'paused' }, T: { status: 'paused' }, U: { status: 'dropped' } }, at, none, '2026-12-23'), { S: { status: 'paused', stop: { b: 2, c: 'location 20', d: '2026-12-23' } }, T: { status: 'paused' }, U: { status: 'dropped' } });
  assert.deepEqual(pausedAt({ S: { status: 'paused' } }, at, () => ({ b: 1 }), 'x'), { S: { status: 'paused' } });
  assert.deepEqual(pausedAt({ S: { status: 'paused', stop: null } }, at, none, 'x'), { S: { status: 'paused', stop: null } });
});
