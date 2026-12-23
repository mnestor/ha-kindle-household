// The Settings page: what is shown to whom, and that connecting always says whose account it is.
const test = require('node:test'), assert = require('node:assert/strict');
const { connectPanel, settingsParts, mustLook } = require('../kindle_household/shelves/page/page-settings.js');

const ann = { id: 'ann', name: 'Ann', first: true, you: true, user: 'u1', account: { ok: true, name: 'Ann Amazon', checked: '2026-12-23T06:00:00+00:00', why: '' }, email: 'ann@example.com', alerts: true };
const ben = { id: 'ben', name: 'Ben', you: false, user: null, account: null, empty: true };
const page = (more = {}) => settingsParts({ you: { id: 'u1', name: 'Ann A.', admin: true }, readers: [ann, ben], most: 2, users: [], devices: [], mail: {}, trouble: [], library: 9, connect: null, ...more }, 1000);

test('the account is named before it is used, and one that is in use already is pointed out', () => {
  const html = connectPanel({ state: 'found', account: 'Kim <b>', text: 'It works.', same: 'Ann' }, ben, 0);
  assert.match(html, /Kim &lt;b&gt;/); assert.match(html, /account Ann is connected with/); assert.match(html, /btn go" type="button" data-do="cancel"/);
  assert.doesNotMatch(connectPanel({ state: 'code', code: 'AB12', until: 1600 }, ben, 1000), /confirm/);
  assert.match(connectPanel({ state: 'code', code: 'AB12', until: 1600 }, ben, 1000), /AB12[^]*another 10 min/);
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
test('each beginning says what to do first', () => {
  assert.match(page({ readers: [] }).intro, /adding who reads here/); assert.match(page({ readers: [], you: { admin: false } }).intro, /Ask somebody/);
  assert.match(page({ readers: [{ ...ann, you: false }, ben] }).intro, /Which reader are you/);
  assert.match(page({ library: null, readers: [{ ...ann, account: null }] }).intro, /Connect the Amazon account of Ann/); assert.equal(page().intro, '');
});
test('it keeps looking only while something is going on', () => {
  const doc = { readers: [ann], library: 9, connect: { state: 'done' } };
  assert.deepEqual([mustLook(doc), mustLook({ ...doc, connect: { state: 'code' } }), mustLook({ ...doc, library: null }), mustLook({ ...doc, importing: true })], [false, true, true, true]);
});
