// Whose a series or book is: adding never takes somebody off, and removing is only about the one named.
const test = require('node:test'), assert = require('node:assert/strict');
const { readersOf, readerChanges, readerChoices, readBy, claimChoices } = require('../kindle_household/shelves/page/page-readers.js');

const by = (...people) => Object.fromEntries(people.map(p => ['by:' + p, true]));
const S = { k: 'S', books: [{ a: 'a1' }, { a: 'a2' }] }, OTHER = { X: { note: 'x' } };

test('adding yourself keeps who was there', () => {
  assert.deepEqual(readerChanges({ S: by('ben') }, 'S', S, { add: ['ann'] }), { S: by('ben', 'ann') });
  assert.deepEqual(readerChanges(OTHER, 'S', S, { add: ['ann'] }), { S: by('ann') });
  assert.equal(readerChanges({ S: by('ann', 'ben') }, 'S', S, { add: ['ann'] }), null);
});
test('taking yourself off leaves the other', () => {
  assert.deepEqual(readerChanges({ S: by('ann', 'ben') }, 'S', S, { remove: ['ann'] }), { S: { 'by:ben': true, 'by:ann': null } });
  assert.equal(readerChanges({ S: by('ben') }, 'S', S, { remove: ['ann'] }), null);
});
test('a status goes with its reader, and does not wait for them to come back', () => {
  const dropped = { S: { ...by('ann', 'ben'), status: 'dropped' } }, left = { S: { ...by('ben'), status: 'dropped' } };
  assert.deepEqual(readerChanges(dropped, 'S', S, { remove: ['ann'], me: 'ann' }), { S: { 'by:ben': true, 'by:ann': null, status: null } });
  assert.deepEqual(readerChanges(left, 'S', S, { add: ['ann'], me: 'ann' }), { S: { ...by('ben', 'ann'), status: null } });   // left from before this rule
  // These marks are ann's own, so a change about ben says nothing of a status.
  assert.deepEqual(readerChanges(dropped, 'S', S, { remove: ['ben'], me: 'ann' }), { S: { 'by:ann': true, 'by:ben': null } });
});
test('a series goes by its books until somebody is named for it', () => {
  const marks = { a1: by('ann'), a2: by('kim') };
  assert.deepEqual(readersOf(marks, 'S', S), ['ann', 'kim']);
  assert.deepEqual(readersOf({ ...marks, S: by('ben') }, 'S', S), ['ben']);
  assert.deepEqual(readerChanges(marks, 'S', S, { add: ['ben'] }), { S: by('ann', 'kim', 'ben') });   // or ann would be lost
});
test('taking somebody off a series takes them off its books too, or they would come back through them', () => {
  const marks = { a1: by('ann'), a2: { note: 'x' } }, changes = readerChanges(marks, 'S', S, { remove: ['ann'] });
  assert.deepEqual(changes, { S: { 'by:ann': null }, a1: { 'by:ann': null } });
});
test('without a connection the page goes by what it was made with', () => {
  assert.deepEqual(readersOf({}, 'S', { ...S, by: ['ben'] }), ['ben']);
  assert.deepEqual(readersOf(OTHER, 'S', { ...S, by: ['ben'] }), []);   // the marks are known, and say nobody
});
test('the buttons name who they are about', () => {
  const who = { me: 'ann', them: 'ben', other: 'Ben' }, text = own => readerChoices(own, who).map(([, t]) => t);
  assert.deepEqual([text(''), text('ann'), text('ben'), text('both')],
    [['Mine', 'Ben’s'], ['Not mine', 'Ben’s too'], ['Mine too', 'Take off Ben’s shelf'], ['Not mine', 'Take off Ben’s shelf']]);
  assert.deepEqual(['', 'ann', 'ben', 'both'].map(own => readBy(own, who)), ['nobody yet', 'you', 'Ben', 'you and Ben']);
});
test('a borrowed book offers only to add somebody, never to take anybody off', () => {
  const me = { me: 'ann', them: 'ben', other: 'Ben' };
  assert.deepEqual(claimChoices('', me), [['mine', 'Mine'], ['theirs', 'Ben’s'], ['both', 'Both of us']]);
  assert.deepEqual(claimChoices('ann', me), [['theirs', 'Ben’s too']]);
  assert.deepEqual(claimChoices('ben', me), [['mine', 'Mine too']]);
  assert.deepEqual(claimChoices('both', me), []);
});
test('with one reader there is nobody else to name', () => {
  const me = { me: 'ann', them: undefined, other: undefined };
  assert.deepEqual([readerChoices('', me), readerChoices('ann', me), claimChoices('', me)], [[['mine', 'Mine']], [['notmine', 'Not mine']], [['mine', 'Mine']]]);
});
