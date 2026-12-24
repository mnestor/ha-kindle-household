// The Settings page: what is shown to whom, and that connecting always says whose account it is.
const test = require('node:test'), assert = require('node:assert/strict');
const { connectPanel, leaveQuestion, replaceQuestion, settingsParts, mustLook } = require('../kindle_household/shelves/page/page-settings.js');

const ann = { id: 'ann', name: 'Ann', first: true, you: true, user: 'u1', account: { ok: true, name: 'Ann Amazon', checked: '2026-12-23T06:00:00+00:00', why: '' }, email: 'ann@example.com', alerts: true };
const ben = { id: 'ben', name: 'Ben', you: false, user: null, account: null, empty: true };
const page = (more = {}) => settingsParts({ you: { id: 'u1', name: 'Ann A.', admin: true }, readers: [ann, ben], most: 2, users: [], devices: [], mail: {}, trouble: [], library: 9, shelves: true, sync: { state: 'done', first: true, why: '' }, connect: null, ...more }, 1000);

test('the account is named before it is used, and one that is in use already is pointed out', () => {
  const html = connectPanel({ state: 'found', account: 'Kim <b>', text: 'It works.', same: 'Ann' }, ben, 0);
  assert.match(html, /Kim &lt;b&gt;/); assert.match(html, /account Ann is connected with/); assert.match(html, /btn go" type="button" data-do="cancel"/);
  assert.doesNotMatch(connectPanel({ state: 'code', code: 'AB12', until: 1600 }, ben, 1000), /confirm/);
  assert.match(connectPanel({ state: 'code', code: 'AB12', until: 1600 }, ben, 1000), /AB12[^]*another 10 min/);
});
test('of the account of somebody else only that it is being connected is known', () => {
  const p = page({ you: { id: 'u2', name: 'Ben', admin: false }, readers: [{ ...ann, you: false }, { ...ben, you: true, user: 'u2' }], connect: { person: 'ann', state: 'code' } });
  assert.match(p.readers, /data-do="start" data-of="ben" disabled/); assert.doesNotMatch(p.readers, /amazon\.com\/code/);
});
test('replacing everything is asked about first, by name, and what was replaced can be put back', () => {
  const ask = replaceQuestion({ readers: [ann, { ...ben, name: 'B <b>' }] }, 'old <x>.db');
  assert.match(ask, /Ann and B &lt;b&gt;/); assert.match(ask, /old &lt;x&gt;\.db/); assert.match(ask, /data-do="keep"[^]*data-do="replace"/);
  assert.equal(replaceQuestion({ readers: [] }, 'x.db'), '');   // nothing here yet to lose
  assert.match(page({ copies: [{ name: 'shelves-before-20261223-190000.db', at: '2026-12-23T19:00:00' }] }).more, /data-do="restore" data-of="shelves-before-20261223-190000\.db"/);
  assert.doesNotMatch(page({ copies: [] }).more, /data-do="restore"/);
});
test('while one account is being connected no second one can be started', () => {
  assert.match(page({ connect: { person: 'ann', state: 'code', code: 'X', until: 1600 } }).readers, /data-do="start" data-of="ben" disabled/);
});
test('somebody who does not manage Home Assistant sees only their own things', () => {
  const p = page({ you: { id: 'u2', name: 'Ben', admin: false }, readers: [{ ...ann, you: false }, { ...ben, you: true, user: 'u2' }] });
  assert.deepEqual([p.mail, p.collections, p.more], ['', '', '']); assert.ok(p.emails);
  assert.match(p.readers, /data-do="start" data-of="ben"/); assert.doesNotMatch(p.readers, /data-of="ann"/);
});
test('the collections say which account is still missing', () => {
  assert.match(page().collections, /Not connected yet: Ben\./);
  assert.doesNotMatch(page({ readers: [ann, { ...ben, account: ann.account }] }).collections, /Not connected yet/);
});
test('the first reader is who connects, the others are picked from the logins of Home Assistant', () => {
  const users = [{ id: 'u1', name: 'Ann A.' }, { id: 'u2', name: 'Kim <b>' }], none = page({ readers: [] }).readers;
  assert.match(none, /data-form="begin"[^]*value="Ann A\."[^]*Connect Amazon/); assert.doesNotMatch(none, /data-form="join"/);
  const one = page({ readers: [ann], users, all_users: true }).readers;
  assert.match(one, /data-form="join"[^]*<option value="u2">Kim &lt;b&gt;/); assert.doesNotMatch(one, /<option value="u1">Ann A\.<\/option>[^]*data-form="join"[^]*u1/);
  assert.doesNotMatch(one, /open Kindle once/); assert.match(page({ readers: [ann], users }).readers, /open Kindle once/);
  assert.equal(page({ readers: [], you: { admin: false } }).readers, ''); assert.doesNotMatch(page({ readers: [ann, ben] }).readers, /data-form="join"/);
});
test('with one shared account it says that nothing is read about how far anybody is', () => {
  const own = page().accounts, shared = page({ shared: true });
  assert.match(own, /value="own" data-shared checked/); assert.match(shared.accounts, /value="shared" data-shared checked/); assert.match(shared.accounts, /does not say whose/);
  assert.doesNotMatch(shared.readers, /data-do="start" data-of="ben"/); assert.match(shared.readers, /Uses the Amazon account of Ann/); assert.doesNotMatch(shared.collections, /Not connected yet/);
  assert.equal(page({ readers: [ann] }).accounts, ''); assert.equal(page({ you: { admin: false } }).accounts, '');
});
test('who cannot connect the library is told who can', () => {
  const start = { readers: [{ ...ann, you: false, account: null }, { ...ben, you: true }], library: null };
  assert.match(page({ ...start, you: { admin: false, name: 'Ben' } }).intro, /waits until Ann/); assert.match(page({ ...start, you: { admin: true, name: 'Kim' } }).intro, /Connect the Amazon account of Ann/);
});
test('the mail server is only shown here, with what is still missing and where to set it', () => {
  const none = page().mail; assert.match(none, /No mail server is set/); assert.match(none, /Configuration/); assert.match(none, /test-mail"[^>]* disabled/); assert.doesNotMatch(none, /<input/);
  const half = page({ mail: { host: 'mail.example.com' } }).mail; assert.match(half, /sender is missing/); assert.match(half, /test-mail"[^>]* disabled/);
  const all = page({ mail: { host: 'mail.example.com', from: 'k@example.com', to: '' } }).mail; assert.match(all, /mail\.example\.com[^]*k@example\.com/); assert.match(all, /weekly summary goes to nobody/); assert.doesNotMatch(all, /test-mail"[^>]* disabled/);
});
test('one reader can have several devices, each shown with what is on it', () => {
  const devices = [{ id: 'K<1', name: '', person: 'ben', books: 12, titles: ['One & Two', 'Three'] }, { id: 'P2', name: 'Phone', person: 'ben', books: 1, titles: ['Four'] }, { id: 'P3', name: '', person: null, books: 0, titles: [] }];
  const html = page({ devices }).devices; assert.equal(html.match(/<option value="ben" selected/g).length, 2);
  assert.match(html, /K&lt;1[^]*12 books, such as “One &amp; Two” and “Three”/); assert.match(html, /1 book: “Four”[^]*value="Phone"/); assert.match(html, /no books now/);
  assert.equal(page().devices, ''); assert.equal(page({ devices, you: { admin: false } }).devices, ''); assert.doesNotMatch(page({ devices }).readers, /Their Kindle/);
});
test('Hardcover: how to get a token when there is none, and never the token', () => {
  const none = page({ hardcover: { set: false } }).hardcover, set = page({ hardcover: { set: true, at: '2026-12-23T08:20:00+00:00' } }).hardcover;
  assert.match(none, /hardcover\.app\/account\/api/); assert.match(none, /Configuration/); assert.doesNotMatch(none, /<input/);
  assert.match(set, /Dec 23/); assert.doesNotMatch(set, /account\/api/); assert.match(page({ hardcover: { set: true } }).hardcover, /next weekly sync/);
  assert.equal(page({ hardcover: { set: false }, you: { admin: false } }).hardcover, '');
});
test('the pages at Amazon are there for everybody, once there is a reader', () => {
  const html = page({ you: { admin: false } }).amazon, links = html.match(/<a [^>]*>/g);
  assert.ok(links.length >= 5); for (const a of links) assert.match(a, /href="https:\/\/www\.amazon\.com\/[^"]+" target="_blank" rel="noopener"/);
  assert.equal(page({ readers: [] }).amazon, '');
});
test('it says when the library is read', () => {
  assert.match(page({ times: { weekly: [2, 8, 0], keepalive: [null, 6, 5], 'mail-releases': [null, 7, 30] } }).times, /Wednesday at 8:00[^]*6:05[^]*7:30/); assert.equal(page().times, '');
});
test('each beginning says what to do first', () => {
  assert.match(page({ readers: [] }).intro, /Connect the Amazon account that has the library/); assert.match(page({ readers: [], you: { admin: false } }).intro, /Ask an administrator/);
  assert.match(page({ readers: [{ ...ann, you: false }, ben] }).intro, /not linked to a shelf/);
  assert.match(page({ library: null, sync: { state: 'idle' }, readers: [{ ...ann, account: null }] }).intro, /Connect the Amazon account of Ann/); assert.equal(page().intro, '');
});
test('it keeps looking only while something is going on', () => {
  const doc = { readers: [ann], library: 9, sync: { state: 'done' }, connect: { state: 'done' } };
  assert.deepEqual([mustLook(doc), mustLook({ ...doc, connect: { state: 'code' } }), mustLook({ ...doc, sync: { state: 'running' } }), mustLook({ ...doc, importing: true })], [false, true, true, true]);
});
test('while the library is read for the first time it sends people to their shelf', () => {
  const first = more => page({ sync: { state: 'running', first: true, why: '', ...more } }).intro;
  assert.match(first(), /first time[^]*fill in[^]*href="\.\/"/); assert.equal(first({ first: false }), '');
  assert.match(first({ state: 'failed', why: 'broken' }), /Try again/); assert.equal(first({ state: 'failed', why: 'signin' }), '');   // the reader's card says that one
});
test('a device has the name Amazon gives it until it gets another, and never its whole number', () => {
  const d = { id: 'A0NUMBER1234', name: '', called: '', person: null, books: 0, titles: [] }, shown = more => page({ devices: [{ ...d, ...more }] }).devices;
  assert.match(shown({}), /<b>Device ending in 1234<\/b>/); assert.match(shown({ called: 'Kim’s iPad' }), /<b>Kim’s iPad<\/b>/); assert.match(shown({ called: 'Kim’s iPad', name: 'Tablet' }), /<b>Tablet<\/b>/);
});

test('removing a reader asks first, and keeping comes before removing', () => {
  const ask = leaveQuestion({ id: 'b', name: 'B <b>' });
  assert.match(ask, /Remove B &lt;b>|Remove B &lt;b&gt;/); assert.ok(ask.indexOf('data-do="stay"') > 0 && ask.indexOf('data-do="stay"') < ask.indexOf('data-do="left"'));
  assert.match(ask, /data-of="b"/);
});

test('without Home Assistant nothing sends anybody there, except to connect it', () => {
  const on = { proxied: true, mail: {}, hardcover: { set: false }, times: { weekly: [2, 8, 0], keepalive: [null, 6, 0], 'mail-releases': [null, 7, 30] } };
  const admin = { ...page(on), more: '' }, one = page({ ...on, readers: [ann] }), other = page({ ...on, readers: [], you: { admin: false, name: 'Ben' } }), unknown = page({ ...on, you: { admin: false, name: 'Kim' }, readers: [{ ...ann, you: false }] });
  for (const parts of [admin, one, other, unknown]) for (const [name, html] of Object.entries(parts)) assert.doesNotMatch(html, name === 'more' ? /finds the app by itself/ : /Home Assistant|integration/, name);
  assert.match(admin.mail, /MAIL_SERVER/); assert.match(admin.times, /SYNC_DAY/); assert.match(admin.hardcover, /HARDCOVER_TOKEN/); assert.match(one.readers, /open the shelves once/);
  const by = page({ ...on, integration: { host: 'c0ffee', port: 8098, key: 'k' } }).more; assert.match(by, /8098/); assert.doesNotMatch(by, /c0ffee/);
});
