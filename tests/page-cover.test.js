const test = require('node:test');
const assert = require('node:assert/strict');
const { coverPos } = require('../kindle_household/shelves/page/page-cover.js');

test('the first wanted book that has a cover', () => assert.equal(coverPos({ 3: 'a', 5: 'b' }, [4, undefined, 5]), '5'));
test('otherwise the closest book before the wanted one', () => assert.equal(coverPos({ 1: 'a', 3: 'b', 9: 'c' }, [5]), '3'));
test('otherwise the closest after it', () => assert.equal(coverPos({ 7: 'a', 9: 'c' }, [5]), '7'));
test('numbers are compared as numbers', () => assert.equal(coverPos({ 2: 'a', 10: 'b' }, [11]), '10'));
test('a series without numbers uses its newest book', () => assert.equal(coverPos({ '*': 'a' }, [1]), '*'));
test('no covers at all', () => { assert.equal(coverPos(undefined, [1]), null); assert.equal(coverPos({}, []), null); });
