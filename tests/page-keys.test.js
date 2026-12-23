const test = require('node:test');
const assert = require('node:assert/strict');
const { keyAction, readerKeys } = require('../kindle_household/shelves/page/page-keys.js');
const two = [{ id: 'ann', name: 'Ann' }, { id: 'ben', name: 'Ben' }];
const press = (key, more = {}) => keyAction({ key, ...more }, { typing: false, letters: readerKeys(two, 'ann'), ...more });

test('every reader has a letter of their own name that does nothing else', () => {
  assert.deepEqual([press('a'), press('e')], [{ mark: 'mine' }, { mark: 'theirs' }]);   // b means both
  assert.deepEqual(press('a', { letters: readerKeys(two, 'ben') }), { mark: 'theirs' });
  const keys = (...names) => Object.keys(readerKeys(names.map(name => ({ id: name, name })), names[0]));
  assert.deepEqual([keys('Maria', 'Mona'), keys('Bud', 'Élise')], [['m', 'o'], ['1', 'é']]);
});
test('with one reader there is no both', () => {
  const letters = readerKeys(two.slice(0, 1), 'ann');
  assert.deepEqual([press('b', { letters }), press('a', { letters }), press('u', { letters })], [null, { mark: 'mine' }, { mark: 'notmine' }]);
});
test('the other marks, moving, and going to a field', () => {
  assert.deepEqual(['b', 'u', 'f', 'd', 'p', 'h'].map(k => press(k).mark), ['both', 'notmine', 'finished', 'dropped', 'paused', 'hide']);
  assert.deepEqual([press('ArrowDown'), press('ArrowUp')], [{ move: 1 }, { move: -1 }]);
  assert.deepEqual([press('g'), press('n'), press('?'), press('/')], [{ field: 'genre' }, { field: 'note' }, { help: true }, { search: true }]);
  assert.deepEqual(press('c'), { field: 'stop' });
  assert.deepEqual(press('z'), { undo: true });
  assert.deepEqual(press('F'), { mark: 'finished' });   // caps lock
  assert.equal(press('x'), null);
  assert.equal(press(' '), null);   // the row is a button: the browser opens it
});
test('nothing while typing or with Cmd, Ctrl or Alt', () => {
  for (const more of [{ typing: true }, { metaKey: true }, { ctrlKey: true }, { altKey: true }]) assert.equal(press('d', more), null);
});
test('a key held down moves on, but marks only once', () => {
  assert.deepEqual(press('ArrowDown', { repeat: true }), { move: 1 });
  assert.equal(press('d', { repeat: true }), null);
  assert.equal(press('z', { repeat: true }), null);
});
