const test = require('node:test');
const assert = require('node:assert/strict');
const { groupRows, guessPlace, settled, byTitle } = require('../kindle_household/shelves/page/page-groups.js');

const row = (id, au, more) => ({ id, au, ...more });
const shape = groups => groups.map(g => [g.label, g.rows.map(r => r.id)]);

test('by author: everyone has a heading, spelling differences meet, co-authors and narrators do not split, no author comes last', () => {
  const rows = [row(1, 'J.N. Chaney, Someone'), row(2, 'Zoe Solo'), row(3, 'J. N. Chaney; Narrator'), row(4, ''), row(5, 'Andy A'), row(6, 'andy a')];
  assert.deepEqual(shape(groupRows(rows, 'author')), [['Andy A', [5, 6]], ['J.N. Chaney', [1, 3]], ['Zoe Solo', [2]], ['No author', [4]]]);
});
test('by genre: the biggest first, without one last', () => {
  const rows = [row(1, '', { genre: 'Mystery' }), row(2, '', {}), row(3, '', { genre: 'LitRPG' }), row(4, '', { genre: 'LitRPG' }), row(5, '', {}), row(6, '', {})];
  assert.deepEqual(shape(groupRows(rows, 'genre')), [['LitRPG', [3, 4]], ['Mystery', [1]], ['No genre', [2, 5, 6]]]);
});
test('by what is next: in reading order', () => {
  const rows = [row(1, '', { kind: 'caught' }), row(2, '', { kind: 'next' }), row(3, '', { kind: 'borrow' }), row(4, '', { kind: 'book' }), row(5, '', { kind: 'odd' })];
  assert.deepEqual(shape(groupRows(rows, 'kind')), [['Borrowed now', [3]], ['Next book is out', [2]], ['Caught up', [1]], ['Single books', [4]], ['Other', [5]]]);
});
test('not grouped: one group without a heading, in the order given', () => {
  assert.deepEqual(shape(groupRows([row(2), row(1)], '')), [['', [2, 1]]]);
  assert.deepEqual(groupRows([], 'author'), []);
});

const SERIES = [{ t: 'The Immortal Series', au: 'Other Person' }, { t: "Starship's Mage", au: 'Glynn Stewart; X' }, { t: 'Mage', au: 'Glynn Stewart' }];
test('a place is suggested only from a series by the same author that the title names', () => {
  assert.deepEqual(guessPlace("Voice of Mars (Starship's Mage)", 'Glynn Stewart', SERIES), { s: "Starship's Mage", n: null });
  assert.deepEqual(guessPlace("Starship's Mage: Starship's Mage Book 1", 'Glynn  Stewart', SERIES), { s: "Starship's Mage", n: 1 });
  assert.deepEqual(guessPlace('Her Name Is Murder: The Immortal Series', 'A.C. Merkel', SERIES), { s: '', n: null });
});
test('a box set gets no number', () => {
  assert.deepEqual(guessPlace('Emma Frost: Vol 1-5', 'Willow Rose', []).n, [1, 5]);
  assert.deepEqual(guessPlace('Road (Books 2 – 4)', 'X', []).n, [2, 4]);
  assert.equal(guessPlace('Emma Frost: Vol. 2.5', 'Willow Rose', []).n, 2.5);
});
test('new pages are settled when they show every book where the marks put it', () => {
  const doc = (standalone, books) => ({ standalone, series: [{ books }] });
  const marks = { B1: { in: { s: 'X', n: 1 } }, B9: { own: 'ann' } };
  assert.equal(settled(doc([{ a: 'B1' }], []), marks), false);
  assert.equal(settled(doc([{ a: 'K1', also: ['B1'] }], []), marks), false);
  assert.equal(settled(doc([{ a: 'B9' }], [{ a: 'B1', pl: 1 }, { a: 'B2' }]), marks), true);
  assert.equal(settled(doc([], [{ a: 'B1', pl: 1 }]), {}), false);   // taken out again
});

test('a title is sorted without the article it starts with', () => {
  const sorted = list => [...list].sort(byTitle);
  assert.deepEqual(sorted(['Beacon', 'The Atlantis Ship', 'Zed', 'An Apple', 'a Cat']), ['An Apple', 'The Atlantis Ship', 'Beacon', 'a Cat', 'Zed']);
  assert.deepEqual(sorted(['Theft', 'Another', 'A.I. Rising', 'The']), ['A.I. Rising', 'Another', 'The', 'Theft']);   // only a whole word, and only before another
  assert.deepEqual(sorted(['The Ship', 'Ship']), sorted(['Ship', 'The Ship']));   // the same each time
});
test('a book number can be several', () => {
  const { placeNumber, placeWords } = require('../kindle_household/shelves/page/page-groups.js');
  assert.deepEqual(['', ' 3 ', '2.5', '1-5', '1 – 5', 'x', '5-1', '1-'].map(placeNumber), [null, 3, 2.5, [1, 5], [1, 5], undefined, undefined, undefined]);
  assert.deepEqual([null, 3, [1, 5]].map(placeWords), ['part', 'book 3', 'books 1 to 5']);
});
test('a page is behind while it still shows a set where the app put it, and somebody put it elsewhere', () => {
  const doc = { standalone: [], series: [{ books: [{ a: 'B', lo: 1 }] }] };
  assert.equal(settled(doc, {}), true); assert.equal(settled(doc, { B: { in: { s: 'X', n: null } } }), false);
});
