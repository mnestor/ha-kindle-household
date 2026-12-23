const { test } = require('node:test'), assert = require('node:assert');
const { returnQuestion, canReturn } = require('../kindle_household/shelves/page/page-return.js');

test('only books on loan can go back', () => {
  assert.ok(canReturn({ st: 'A' })); assert.ok(!canReturn({ st: 'P' })); assert.ok(!canReturn({ st: 'O', sh: 1 }));
});
test('the question says whose book it is and what happens to the place', () => {
  const both = [{ id: 'ann', name: 'Ann', app: true }, { id: 'ben', name: 'Ben' }];
  const q = (b, own, readers = both) => returnQuestion({ t: 'X', st: 'A', ...b }, own, readers);
  assert.equal(q({}, 'ann').title, 'Return X?');
  assert.match(q({}, 'ann').text, /Ann’s book/); assert.match(q({}, 'ann').text, /place is saved first/);
  assert.match(q({}, 'ben').text, /Ben’s book/); assert.doesNotMatch(q({}, 'ben').text, /place/);
  assert.match(q({}, 'both').text, /both read/); assert.match(q({}, '').text, /Nobody has filed/);
  assert.match(q({ sd: 1 }, 'ann').text, /on Ben’s Kindle now/); assert.doesNotMatch(q({}, 'ann').text, /Kindle now/);
  assert.doesNotMatch(q({ sd: 1 }, 'ann', both.slice(0, 1)).text, /Ann|Ben/);   // alone, there is nobody to tell apart
});
