const { test } = require('node:test'), assert = require('node:assert');
const { kindleLine, createKindle } = require('../kindle_household/shelves/page/page-kindle.js');
const at = Date.UTC(2026, 11, 22, 19, 0) / 1000;

test('says what is going on with the Kindle', () => {
  assert.equal(kindleLine({ state: 'idle' }).text, '');
  assert.match(kindleLine({ state: 'waiting', what: 'marks' }).text, /a minute after your last change/);
  assert.match(kindleLine({ state: 'running', what: 'marks' }).text, /Updating/);
  assert.match(kindleLine({ state: 'running', what: 'books' }).text, /new books/);
  assert.match(kindleLine({ state: 'done', what: 'marks', at }).text, /updated/);
  assert.equal(kindleLine({ state: 'failed', what: 'books', text: 'The Amazon sign-in has expired.' }).text, 'The Amazon sign-in has expired.');
});
test('counts the new books', () => {
  const said = n => kindleLine({ state: 'done', what: 'books', new: n, at }).text;
  assert.match(said(0), /^No new books/); assert.match(said(1), /^1 new book\b(?!s)/); assert.match(said(3), /^3 new books/);
});
test('looks again only while something is going on, and marks trouble', () => {
  const l = s => kindleLine({ what: 'marks', at, ...s });
  assert.ok(l({ state: 'waiting' }).again > 0 && l({ state: 'running' }).again > 0);
  assert.equal(l({ state: 'done' }).again, 0); assert.equal(l({ state: 'failed', text: 'x' }).again, 0);
  assert.ok(l({ state: 'failed', text: 'x' }).bad); assert.ok(!l({ state: 'done' }).bad);
  assert.ok(kindleLine({ state: 'running', what: 'books' }).busy); assert.ok(!l({ state: 'running' }).busy);
});

function page(answers) {
  const log = { shown: [], arrived: 0, waits: [], asked: [] };
  const k = createKindle({ ask: async body => { log.asked.push(body); const a = answers.shift(); if (a instanceof Error) throw a; return a; },
    show: l => log.shown.push(l), arrived: () => { log.arrived++; }, later: f => { log.waits.push(f); return log.waits.length; }, stop: () => {} });
  return { k, log };
}
const running = { state: 'running', what: 'books' }, done = { state: 'done', what: 'books', new: 1, at };
test('takes over the new books when the search ends, once', async () => {
  const { k, log } = page([running, done, done]);
  await k.getBooks(); assert.deepEqual(log.asked[0], { want: 'books' }); assert.equal(log.arrived, 0);
  await log.waits.shift()(); assert.equal(log.arrived, 1); assert.equal(log.waits.length, 0);
  await k.look(); assert.equal(log.arrived, 1);
});
test('a search that ended before the page was opened changes nothing', async () => {
  const { k, log } = page([done]); await k.look(); assert.equal(log.arrived, 0);
});
test('says when it could not ask, and survives a lost connection while waiting', async () => {
  const { k, log } = page([new Error('Only works at home.'), running, new Error('x'), done]);
  await k.getBooks(); assert.deepEqual(log.shown.at(-1), { text: 'Only works at home.', busy: false, bad: true });
  await k.getBooks(); await log.waits.shift()(); await log.waits.shift()(); assert.equal(log.arrived, 1);
});
test('a return is told once, also when the next job has started', async () => {
  const back = { asin: 'B1', ok: true, text: 'Returned X.' }, told = [];
  const answers = [{ state: 'running', what: 'books', returning: true }, { state: 'waiting', what: 'marks', returning: false, back }, { state: 'done', what: 'marks', at, returning: false, back }];
  const waits = [], asked = [], k = createKindle({ ask: async b => { asked.push(b); return answers.shift(); }, show: () => {}, arrived: () => {}, returned: b => told.push(b), later: f => { waits.push(f); return 1; }, stop: () => {} });
  await k.giveBack('B1', false); assert.deepEqual(asked[0], { return: 'B1', sure: false }); assert.deepEqual(told, []);
  await waits.shift()(); assert.deepEqual(told, [back]); await waits.shift()(); assert.equal(told.length, 1);
});
