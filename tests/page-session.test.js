// The session with Home Assistant ends while a phone sleeps. The page has to get a new one by itself.
const { test } = require('node:test'), assert = require('node:assert');
const { createAsk, newSession, syncBar } = require('../kindle_household/shelves/page/page-session.js');
const no = { status: 401 }, yes = { status: 200 };

function asking(answers, renew = async () => {}) {
  const log = { sent: [], renewed: 0, waits: [] };
  const ask = createAsk({ fetch: async (url, how) => { log.sent.push([url, how]); const a = answers.shift(); if (a instanceof Error) throw a; return a; },
    renew: async () => { log.renewed++; return renew(log.renewed); }, wait: async ms => { log.waits.push(ms); } });
  return { ask, log };
}

test('an ended session is renewed and the same request goes out again', async () => {
  const { ask, log } = asking([no, yes]), how = { method: 'PATCH', body: '{}' };
  assert.equal(await ask('api/x', how), yes); assert.deepEqual(log.sent, [['api/x', how], ['api/x', how]]); assert.equal(log.renewed, 1); assert.ok(!ask.lost);
});
test('nothing is renewed for any other answer, or without a connection', async () => {
  const { ask, log } = asking([yes, { status: 403 }, new Error('offline')]);
  await ask('a'); assert.equal((await ask('b')).status, 403); await assert.rejects(ask('c')); assert.equal(log.renewed, 0);
});
test('it waits for a Home Assistant that is still connecting', async () => {
  const { ask, log } = asking([no, yes], async n => { if (n < 3) throw new Error('connecting'); });
  assert.equal(await ask('a'), yes); assert.equal(log.renewed, 3); assert.equal(log.sent.length, 2);
});
test('it gives up after a few times, says so, and recovers later', async () => {
  const { ask } = asking([no, no, no, no, yes]);
  assert.equal((await ask('a')).status, 401); assert.ok(ask.lost); await ask('a'); assert.ok(!ask.lost);
});
test('requests that fail together share one new session', async () => {
  let done; const { ask, log } = asking([no, no, yes, yes], () => new Promise(r => { done = r; }));
  const both = [ask('a'), ask('b')]; await new Promise(setImmediate); done(); await Promise.all(both); assert.equal(log.renewed, 1);
});

function frame(callWS, path = '/abc123_kindle_household', protocol = 'https:') {
  const win = { document: { cookie: '' }, location: { protocol } };
  win.parent = { location: { pathname: path }, document: { querySelector: s => s === 'home-assistant' ? { hass: { callWS } } : null } };
  return win;
}
test('a new session comes from Home Assistant, which knows who is signed in', async () => {
  const asked = [], win = frame(async m => { asked.push(m); return { session: 'new1' }; });
  await newSession(win); assert.deepEqual(asked, [{ type: 'supervisor/ingress/session', slug: 'abc123_kindle_household' }]);
  assert.equal(win.document.cookie, 'ingress_session=new1;path=/api/hassio_ingress/;SameSite=Strict;Secure');
});
test('an older Home Assistant is asked its own way', async () => {
  const asked = [], win = frame(async m => { asked.push(m.type); if (m.type !== 'supervisor/api') throw { code: 'unknown_command' }; return { session: 'new2' }; }, '/hassio/ingress/abc123_kindle_household', 'http:');
  await newSession(win); assert.deepEqual(asked, ['supervisor/ingress/session', 'supervisor/api']); assert.match(win.document.cookie, /=new2;.*Strict$/);
});
test('outside Home Assistant there is nobody to ask', async () => {
  const win = {}; win.parent = win; await assert.rejects(newSession(win));
});

// Without Home Assistant a proxy signs people in. It answers an ended login in one of these ways, and only opening the page again helps.
const kind = type => ({ get: () => type });
test('behind a proxy an ended login is noticed, and nothing is renewed', async () => {
  for (const [r, lost] of [[{ status: 401 }, true], [{ status: 0, type: 'opaqueredirect' }, true], [{ status: 200, headers: kind('text/html; charset=utf-8') }, true], [{ status: 200, headers: kind('application/json') }, false], [{ status: 403, headers: kind('application/json') }, false]]) {
    const sent = [], ask = createAsk({ renew: null, fetch: async (url, how) => { sent.push(how); return r; } });
    assert.equal(await ask('api/x', { method: 'PATCH' }), r); assert.equal(ask.lost, lost); assert.deepEqual(sent, [{ method: 'PATCH', redirect: 'manual' }]);
  }
});
test('behind a proxy a connection that is away is not an ended login', async () => {
  const answers = [{ status: 401 }, new Error('offline')], ask = createAsk({ renew: null, fetch: async () => { const a = answers.shift(); if (a instanceof Error) throw a; return a; } });
  await ask('a'); assert.ok(ask.lost); await assert.rejects(ask('b')); assert.ok(!ask.lost);
});
test('without Home Assistant the bar does not talk about it', () => {
  for (const more of [{}, { lost: true }, { answered: true }, { again: true }]) assert.doesNotMatch(syncBar({ unsent: true, proxied: true, ...more }).text, /Home Assistant/);
  assert.match(syncBar({ unsent: true, lost: true, proxied: true }).text, /login has ended.*kept on this device/);
});

test('the bar only says unsaved when something is, and offers what helps', () => {
  assert.match(syncBar({ unsent: true, lost: false }).text, /^Not saved yet/); assert.doesNotMatch(syncBar({ unsent: false, lost: false }).text, /saved/i);
  assert.equal(syncBar({ unsent: true, lost: false }).button, 'Try again'); assert.equal(syncBar({ unsent: true, lost: true }).button, 'Reload');
});
test('the bar says why, and that nothing is lost', () => {
  const text = more => syncBar({ unsent: true, lost: false, ...more }).text;
  assert.match(text(), /No connection to Home Assistant/); assert.match(text({ lost: true }), /ended/); assert.match(text({ answered: true }), /did not take it/);
  for (const more of [{}, { lost: true }, { answered: true }]) assert.match(text(more), /kept on this device/);
});
test('trying again shows that it is going on, and that it did not help', () => {
  const at = more => syncBar({ unsent: true, lost: false, ...more });
  assert.deepEqual([at({ trying: true }).button, at({ trying: true }).busy, at().busy], ['Trying…', true, false]);
  assert.equal(at({ trying: true }).text, at().text);   // read out only when there is something new
  assert.match(at({ again: true }).text, /^Still not saved/); assert.match(syncBar({ unsent: false, lost: false, again: true }).text, /^Still no connection/);
});
