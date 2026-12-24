// Whose a series or book is. Everybody answers for themselves only: it is mine, or I ignore it.
const test = require('node:test'), assert = require('node:assert/strict');
const { readersOf, shelfChange, standing, readerChoices, whoseIs, claimChoices } = require('../kindle_household/shelves/page/page-readers.js');

const by = (...people) => Object.fromEntries(people.map(p => ['by:' + p, true]));
const S = { k: 'S', books: [{ a: 'a1' }, { a: 'a2' }] }, OTHER = { X: { note: 'x' } };
const change = (marks, action, key = 'S', x = S) => shelfChange(marks, key, x, action, 'ann');

test('taking something as yours says nothing about anybody else', () => {
  assert.deepEqual(change({ S: by('ben') }, 'mine'), { S: by('ann') });
  assert.deepEqual(change(OTHER, 'mine'), { S: by('ann') });
  assert.equal(change({ S: by('ann', 'ben') }, 'mine'), null);
});
test('ignoring takes only yourself off, and is an answer for what was never yours', () => {
  assert.deepEqual(change({ S: by('ann', 'ben') }, 'ignore'), { S: { ignored: true, 'by:ann': null } });
  assert.deepEqual(change({ S: by('ben') }, 'ignore'), { S: { ignored: true } });
  assert.deepEqual(change(OTHER, 'ignore'), { S: { ignored: true } });
  assert.equal(change({ S: { ignored: true } }, 'ignore'), null);
});
test('what is ignored can be taken back, or taken as yours', () => {
  assert.deepEqual(change({ S: { ...by('ben'), ignored: true } }, 'later'), { S: { ignored: null } });
  assert.deepEqual(change({ S: { ignored: true } }, 'mine'), { S: { ...by('ann'), ignored: null } });
  assert.equal(change({ S: by('ben') }, 'later'), null);
  // Hidden without being anybody's is from before there was Ignore, and means the same.
  assert.deepEqual(change({ S: { hidden: true } }, 'later'), { S: { hidden: null } });
  assert.deepEqual(change({ S: { hidden: true } }, 'mine'), { S: { ...by('ann'), hidden: null } });
  assert.equal(change({ S: { hidden: true } }, 'ignore'), null);
});
test('a status goes with its reader, and does not wait for them to come back', () => {
  assert.deepEqual(change({ S: { ...by('ann', 'ben'), status: 'dropped', hidden: true } }, 'ignore'), { S: { ignored: true, 'by:ann': null, status: null, hidden: null } });
  assert.deepEqual(change({ S: { ...by('ben'), status: 'dropped' } }, 'mine'), { S: { ...by('ann'), status: null } });   // left from before this rule
});
test('a series is read by who is named for it or for one of its books', () => {
  const marks = { a1: by('ann'), a2: by('kim') };
  assert.deepEqual(readersOf(marks, 'S', S), ['ann', 'kim']);
  assert.deepEqual(readersOf({ ...marks, S: by('ben') }, 'S', S), ['ben', 'ann', 'kim']);
  assert.equal(change(marks, 'mine'), null);
});
test('taking yourself off a series takes you off its books too, or you would come back through them', () => {
  assert.deepEqual(change({ a1: by('ann', 'ben'), a2: { note: 'x' } }, 'ignore'), { S: { ignored: true, 'by:ann': null }, a1: { 'by:ann': null } });
});
test('without a connection the page goes by what it was made with', () => {
  assert.deepEqual(readersOf({}, 'S', { ...S, by: ['ben'] }), ['ben']);
  assert.deepEqual(readersOf(OTHER, 'S', { ...S, by: ['ben'] }), []);   // the marks are known, and say nobody
});
test('where something stands for one reader', () => {
  const at = (own, mark = {}) => { const { apart, unfiled, notMine, ignored } = standing(own, 'ann', mark); return [apart, unfiled, notMine, ignored]; };
  assert.deepEqual(at(''), ['unfiled', true, false, false]);
  assert.deepEqual(at('ben'), ['undecided', false, true, false]);
  assert.deepEqual([at('ann'), at('both')], [['', false, false, false], ['', false, false, false]]);
  assert.deepEqual([at('', { ignored: true }), at('ben', { ignored: true }), at('', { hidden: true })], [['ignored', false, false, true], ['ignored', false, true, true], ['ignored', false, false, true]]);
  assert.deepEqual(at('ann', { hidden: true }), ['', false, false, false]);   // theirs, and hidden
});
test('the buttons are about whoever presses them', () => {
  const text = (own, mark) => readerChoices(standing(own, 'ann', mark || {})).map(([, t]) => t);
  assert.deepEqual([text(''), text('ann'), text('ben'), text('both')], [['Mine', 'Ignore'], ['Ignore'], ['Mine too', 'Ignore'], ['Ignore']]);
  assert.deepEqual(text('ben', { ignored: true }), ['Mine too', 'Sort it later']);
  const who = { me: 'ann', other: 'Ben' };
  assert.deepEqual(['', 'ann', 'ben', 'both'].map(own => whoseIs(own, who)), ['nobody’s yet', 'yours', 'Ben’s', 'yours and Ben’s']);
});
test('a borrowed book offers only to take it, never to let it go', () => {
  assert.deepEqual(['', 'ann', 'ben', 'both'].map(own => claimChoices(standing(own, 'ann', {}))), [[['mine', 'Mine']], [], [['mine', 'Mine too']], []]);
});
