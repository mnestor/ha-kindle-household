const test = require('node:test');
const assert = require('node:assert/strict');
const { keyAction, readerKeys, takeKeys } = require('../kindle_household/shelves/page/page-keys.js');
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

test('inside Home Assistant the page takes the keys, or "?" would open the help of Home Assistant', () => {
  const page = ({ outer = true, own = false } = {}) => {
    const on = {}, win = { took: 0, focus() { win.took++; own = true; }, addEventListener: (n, f) => { on[n] = f; }, document: { hasFocus: () => own, documentElement: { addEventListener: (n, f) => { on[n] = f; } } } };
    win.parent = { document: { hasFocus: () => outer } };
    return { win, on, lose: () => { own = false; } };
  };
  const a = page(); takeKeys(a.win); assert.equal(a.win.took, 1);
  a.on.mouseenter(); assert.equal(a.win.took, 1);            // has them already
  a.lose(); a.on.mouseenter(); assert.equal(a.win.took, 2);  // back from the sidebar of Home Assistant
  const away = page({ outer: false }); takeKeys(away.win); assert.equal(away.win.took, 0);   // somebody is in another window
  const alone = page(); alone.win.parent = alone.win; takeKeys(alone.win); assert.equal(alone.win.took, 0);
  const other = page(); Object.defineProperty(other.win.parent, 'document', { get() { throw new Error('another site'); } }); takeKeys(other.win); assert.equal(other.win.took, 0);
});
