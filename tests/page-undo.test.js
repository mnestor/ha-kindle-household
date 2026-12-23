const test = require('node:test');
const assert = require('node:assert/strict');
const { createUndo } = require('../kindle_household/shelves/page/page-undo.js');

test('changes come back newest first, one at a time', () => {
  const undos = createUndo(20);
  undos.push('a'); undos.push('b');
  assert.deepEqual([undos.size, undos.pop(), undos.pop(), undos.pop(), undos.size], [2, 'b', 'a', undefined, 0]);
});
test('only the last ones are kept', () => {
  const undos = createUndo(2);
  ['a', 'b', 'c'].forEach(undos.push);
  assert.deepEqual([undos.pop(), undos.pop(), undos.pop()], ['c', 'b', undefined]);
});
