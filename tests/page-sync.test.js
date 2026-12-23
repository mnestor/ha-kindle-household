const { test } = require('node:test'), assert = require('node:assert');
const PAGE = '../kindle_household/shelves/page/';
const { syncLine, nothingYet, uncounted, anchors, lostText } = require(PAGE + 'page-sync.js'), { createKindle, kindleLine } = require(PAGE + 'page-kindle.js'), { seriesView } = require(PAGE + 'page-view.js');
const going = (stage, more) => ({ state: 'running', stage, done: 0, total: 0, first: true, drawn: 0, ...more });

test('each stage says what it does, and the number is kept apart from it', () => {
  assert.match(syncLine(going('library')).text, /first time/); assert.doesNotMatch(syncLine(going('library', { first: false })).text, /first time/);
  const l = syncLine(going('series', { done: 3, total: 9 })); assert.match(l.text, /can be filed.*what comes next/); assert.equal(l.count, '3 of 9'); assert.doesNotMatch(l.text, /\d/); assert.ok(l.busy);
  assert.match(syncLine(going('genres')).text, /genres/); assert.match(syncLine(going('extras')).text, /covers/);
});
test('a lost sign-in says whose it is and what stops', () => {
  const both = [{ id: 'ann', name: 'Ann' }, { id: 'ben', name: 'Ben' }];
  assert.equal(lostText([], both), '');
  assert.match(lostText(['ann'], both), /^Ann’s Amazon sign-in was lost.*no new books/);   // the library is read with the first reader's
  assert.match(lostText(['ben'], both), /^Ben’s Amazon sign-in was lost.*reading places and Kindle collections/); assert.doesNotMatch(lostText(['ben'], both), /new books/);
  assert.match(lostText(['ann', 'ben'], both), /^Both Amazon sign-ins were lost/);
});
test('the end is only said to who saw it going on, and a later failure does not stay for a week', () => {
  assert.equal(syncLine({ state: 'done' }, false), null); assert.match(syncLine({ state: 'done', first: true }, true).text, /complete/); assert.equal(syncLine({ state: 'idle' }), null);
  assert.equal(syncLine({ state: 'failed', why: 'broken', first: false }, false), null); assert.equal(syncLine({ state: 'failed', why: 'broken', first: false }, true).retry, false);
});
test('a first read that failed says what to do', () => {
  const l = syncLine({ state: 'failed', why: 'broken', first: true }); assert.ok(l.bad && l.retry);
  const s = syncLine({ state: 'failed', why: 'signin', first: true }); assert.match(s.text, /Settings/); assert.ok(!s.retry);
  assert.match(nothingYet({ state: 'failed', why: 'signin' }), /href="settings"/); assert.match(nothingYet({ state: 'failed', why: 'broken' }), /Try again/);
  assert.match(nothingYet(going('library')), /few minutes/); assert.match(nothingYet({ state: 'done' }), /no Kindle books/); assert.equal(nothingYet({ state: 'idle' }), '');
});
test('numbers that would be wrong are not given', () => {
  assert.equal(uncounted(going('library'), 0), 'all'); assert.equal(uncounted(going('series'), 5), 'next'); assert.equal(uncounted(going('genres'), 5), '');
  assert.equal(uncounted(going('series', { first: false }), 5), ''); assert.equal(uncounted({ state: 'done' }, 5), ''); assert.equal(uncounted({ state: 'idle' }, 0), '');
});
test('the row with the focus stays where it is, else the open one, else the first in sight', () => {
  const rows = [{ key: 'a', top: -90, bottom: -10 }, { key: 'b', top: -10, bottom: 80 }, { key: 'c', top: 80, bottom: 160 }, { key: 'd', top: 900, bottom: 990 }];
  const keys = more => anchors(rows, { from: 0, to: 800, ...more }).map(r => r.key);
  assert.deepEqual(keys({}), ['b', 'c']); assert.deepEqual(keys({ open: 'c' }), ['c', 'b']); assert.deepEqual(keys({ focused: 'c', open: 'b' }), ['c', 'b']); assert.deepEqual(keys({ open: 'd' }), ['b', 'c']);
});

function page(answers, { drawn = 0, syncing = false, fills = [] } = {}) {
  const log = { shown: [], waits: [], asked: [], filled: 0 };
  const k = createKindle({ ask: async body => { log.asked.push(body); const a = answers.shift(); if (a instanceof Error) throw a; return { state: 'idle', what: 'marks', ...a }; }, drawn, syncing,
    show: l => log.shown.push(l), arrived: () => assert.fail('not a search'), fill: async () => { log.filled++; return fills.length ? fills.shift() : true; }, later: f => { log.waits.push(f); return 1; }, stop: () => {} });
  return { k, log, next: () => log.waits.shift()() };
}
test('it fetches the shelf again each time it was made, and stops looking at the end', async () => {
  const { k, log, next } = page([{ sync: going('library') }, { sync: going('series', { drawn: 5 }) }, { sync: going('series', { drawn: 5 }) }, { sync: { state: 'done', first: true, drawn: 9 } }]);
  await k.look(); assert.equal(log.filled, 0); await next(); assert.equal(log.filled, 1); await next(); assert.equal(log.filled, 1);
  await next(); assert.equal(log.filled, 2); assert.equal(log.waits.length, 0); assert.match(log.shown.at(-1).text, /complete/); assert.ok(!log.shown.at(-1).busy);
});
test('while somebody is busy the new data waits, also after the end', async () => {
  const end = { sync: { state: 'done', drawn: 9 } }, { k, log, next } = page([{ sync: going('extras', { first: false }) }, end, end, end], { fills: [false, false, true] });
  await k.look(); await next(); await next(); assert.equal(log.waits.length, 1); await next(); assert.equal(log.waits.length, 0); assert.equal(log.filled, 3); assert.match(log.shown.at(-1).text, /up to date/);
});
test('a page that has the newest data does not fetch it', async () => {
  const { k, log } = page([{ sync: { state: 'done', drawn: 9 } }], { drawn: 9 }); await k.look(); assert.equal(log.filled, 0); assert.equal(log.waits.length, 0);
});
test('a lost connection is said, and it goes on when it is back', async () => {
  const { k, log, next } = page([{ sync: going('series') }, new Error('Home Assistant could not be reached.'), { sync: going('genres') }]);
  await k.look(); await next(); assert.ok(log.shown.at(-1).bad); await next(); assert.match(log.shown.at(-1).text, /genres/);
});
test('a return is told before a sync that goes on, and the sync is still followed', () => {
  const l = kindleLine({ state: 'running', what: 'return', returning: true, sync: going('series') }); assert.match(l.text, /Returning/); assert.ok(l.again);
});
test('trying again asks for the whole library', async () => {
  const { k, log } = page([{ sync: going('library') }]); await k.readAgain(); assert.deepEqual(log.asked, [{ want: 'library' }]);
});
test('trying again can be pressed once more when it could not be asked', async () => {
  const { k, log } = page([new Error('No connection.')]); await k.readAgain(); assert.ok(log.shown.at(-1).retry);
});
test('a search for new books after a sync says how it went', () => {
  const sync = { state: 'done', first: true, at: 100 }, books = (state, at) => kindleLine({ what: 'books', state, at, new: 2, text: 'It broke.', sync }, true);
  assert.match(books('running', 0).text, /Getting new books/); assert.ok(books('waiting', 0).again); assert.match(books('done', 200).text, /^2 new books/); assert.equal(books('failed', 200).text, 'It broke.');
  assert.match(books('done', 50).text, /complete/);   // that one was before the sync
  assert.ok(kindleLine({ what: 'books', state: 'done', at: 200, sync: { state: 'failed', why: 'broken', first: true, at: 100 } }).retry);
});
test('it does not call the shelf complete while the last data still waits', async () => {
  const end = { sync: { state: 'done', first: true, drawn: 9 } }, { k, log, next } = page([{ sync: going('extras') }, end, end], { fills: [false, true] });
  await k.look(); await next(); assert.match(log.shown.at(-1).text, /more to show/); assert.ok(log.shown.every(l => !/complete/.test(l.text)));
  await next(); assert.match(log.shown.at(-1).text, /complete/);
});
test('a page made during a sync follows it even when its first question fails', async () => {
  const { k, log } = page([new Error('x')], { syncing: true }); await k.look(); assert.equal(log.waits.length, 1); assert.ok(log.shown.at(-1).bad);
});

test('a series that is not looked up yet claims nothing about what comes next', () => {
  const s = { k: 'S', t: 'S', hi: 2, n: 5, have: 2, pos: { 1: 'P', 2: 'P' }, pre: {}, st: 'wait', books: [], gaps: [] }, view = (mark, more) => seriesView({ ...s, ...more }, { mark, own: 'ann', me: 'ann', other: 'Ben', shortDate: d => d, fmtDate: d => d });
  const v = view({}); assert.equal(v.pillText, 'Not checked yet'); assert.equal(v.kind, 'unknown'); assert.equal(v.nextOut, null);
  for (const w of [view({ on: 2 }), view({ on: 5 }), view({ on: 2 }, { n: null })]) { assert.equal(w.pillText, 'Not checked yet'); assert.doesNotMatch(w.where, /caught up|not out|not grabbed/); }
  assert.match(view({ on: 1 }).pillText, /on your Kindle/);
});
