const test = require('node:test');
const assert = require('node:assert/strict');
const { gotBy, bookView, bookMatches, fieldChange, tickNumber, stopText, seriesMatches, stripText, missingOf } = require('../kindle_household/shelves/page/page-items.js');

const who = { me: 'ann', other: 'Ben' };
const see = (book, more) => bookView({ t: 'A Book', au: 'An Author', ...book }, { mark: {}, own: 'ann', read: false, ...who, ...more });

test('a single book has a state like a series', () => {
  const kind = (more, book) => see(book, more).kind;
  assert.equal(kind({}), 'book');
  assert.equal(kind({ own: '' }), 'unfiled');
  assert.equal(kind({ own: 'ben' }), 'undecided');
  assert.deepEqual([kind({ own: '', mark: { ignored: true } }), kind({ own: 'ben', mark: { ignored: true } })], ['ignored', 'ignored']);
  assert.equal(kind({ own: 'both' }), 'book');
  assert.equal(kind({}, { st: 'A' }), 'borrow');
  assert.equal(kind({ mark: { status: 'finished' } }, { st: 'A' }), 'finished');
  assert.equal(kind({ mark: { status: 'dropped' } }), 'dropped');
  assert.equal(see({}, { read: true }).pillText, 'Read');
  assert.equal(kind({ mark: { hidden: true, status: 'dropped' } }), 'hidden');
  assert.equal(see({}, { own: '', mark: { hidden: true } }).unfiled, false);   // hiding is an answer too
});
test('single books are found under the same filters as series', () => {
  const shown = (filter, more, extra, book) => { const b = { t: 'A Book', au: 'An Author', ...book }; return bookMatches(b, see(b, more), { filter, q: '', genre: '', narrow: '', bookGenre: ((more || {}).mark || {}).genre, ...extra }); };
  assert.equal(shown('all'), true);
  assert.equal(shown('single'), true);
  assert.equal(shown('next'), false);
  assert.equal(shown('all', { own: '' }), false);
  assert.equal(shown('unfiled', { own: '' }), true);
  assert.equal(shown('unfiled', { own: '' }, { narrow: 'no' }, { sd: 1 }), false);
  const views = more => ['all', 'unfiled', 'undecided', 'ignored', 'hidden', 'single', 'shared'].filter(f => shown(f, more));
  assert.deepEqual([views({ own: 'ben' }), views({ own: 'ben', mark: { ignored: true } }), views({ own: '', mark: { ignored: true } })], [['undecided'], ['ignored'], ['ignored']]);
  assert.deepEqual(views({ own: 'both', mark: { status: 'dropped' } }), ['shared']);   // who reads it does not depend on how far one got
  assert.deepEqual(views({ own: 'both', mark: { hidden: true } }), ['hidden']);
  assert.equal(shown('all', { own: 'ben', mark: { ignored: true } }, { q: 'book' }), true);
  assert.equal(shown('single', { own: 'ben' }), false);
  assert.equal(shown('shared', { own: 'both' }), true);
  assert.equal(shown('hidden', { mark: { hidden: true } }), true);
  assert.equal(shown('all', { mark: { hidden: true } }), false);
  const done = { mark: { status: 'finished' } }, dropped = { mark: { status: 'dropped' } };
  assert.deepEqual([shown('all', done), shown('all', done, { q: 'book' }), shown('finished', done), shown('single', done)], [false, true, true, false]);
  assert.deepEqual([shown('all', { own: '' }, { q: 'book' }), shown('all', { own: 'ben' }, { q: 'book' }), shown('all', { mark: { hidden: true } }, { q: 'book' }), shown('single', { own: '' }, { q: 'book' })], [true, true, true, false]);
  assert.deepEqual([shown('all', dropped), shown('all', dropped, { q: 'book' }), shown('dropped', dropped), shown('paused', dropped)], [false, true, true, false]);
  assert.equal(shown('all', {}, { q: 'author' }), true);
  assert.equal(shown('all', {}, { q: 'nothing' }), false);
  assert.deepEqual([shown('all', {}, { genre: 'DIY' }), shown('all', { mark: { genre: 'DIY' } }, { genre: 'DIY' })], [false, true]);
});
test('a missing book is one below the latest that nobody said was read elsewhere', () => {
  const missing = v => missingOf({ gaps: [2, 4] }, { marks: new Set(), readThrough: null, manual: false, ...v });
  assert.deepEqual(missing({}), [2, 4]);
  assert.deepEqual(missing({ marks: new Set([2]) }), [4]);
  assert.deepEqual(missing({ readThrough: 3, manual: true }), [4]);
  assert.deepEqual(missing({ readThrough: 3 }), [2, 4]);   // Amazon's flag says how far, not that each was read
  assert.deepEqual(missingOf({}, {}), []);
});
test('what a series is shown under', () => {
  const s = { t: 'A Series', au: 'An Author', books: [{ t: 'First Volume' }], active: 1, onk: 1, coming: { num: 3 }, have: 1, hi: 1, n: 3 };
  const shown = (filter, kind, extra, more) => seriesMatches(s, { kind, coming: s.coming, ...more }, { filter, q: '', genre: '', narrow: '', itsGenre: 'LitRPG', ...extra });
  const under = (kind, more) => ['all', 'borrow', 'next', 'caught', 'started', 'soon', 'gaps', 'kindle', 'shared', 'single', 'recs', 'finished', 'paused', 'dropped', 'hidden', 'unfiled', 'undecided', 'ignored'].filter(f => shown(f, kind, {}, more));
  assert.deepEqual(under('next'), ['all', 'next', 'started', 'soon', 'kindle']);
  assert.deepEqual(under('next', { own: 'both' }), ['all', 'next', 'started', 'soon', 'kindle', 'shared']);   // from the marks: right after somebody took it
  assert.deepEqual(under('finished', { own: 'both' }), ['shared', 'finished']);
  // Put away, but a paused one that is still on a Kindle has to go back some day.
  assert.deepEqual(under('paused'), ['kindle', 'paused']);
  assert.deepEqual(under('dropped'), ['dropped']);
  assert.deepEqual(under('finished'), ['finished']);
  assert.deepEqual(under('hidden', { hidden: true }), ['hidden']);
  for (const apart of ['undecided', 'unfiled', 'ignored']) assert.deepEqual(under(apart, { apart }), [apart]);
  // Searching from the first filter finds it wherever it is, by a book's title too.
  for (const more of [{ hidden: true }, { apart: 'undecided' }, { apart: 'unfiled' }, {}]) assert.equal(shown('all', 'dropped', { q: ' first vol ' }, more), true);
  assert.equal(shown('all', 'next', { q: 'nothing' }), false);
  assert.equal(shown('caught', 'next', { q: 'series' }), false);
  assert.deepEqual([shown('all', 'next', { genre: 'LitRPG' }), shown('all', 'next', { genre: 'DIY', q: 'series' })], [true, false]);
});
test('the number strip in words', () => {
  assert.equal(stripText([['have', 1], ['have', 2], ['borrowed now', 3], ['next', 4]]), 'Books: have 1, 2; borrowed now 3; next 4');
});
test('the strip says which books are read, and a run of numbers as one', () => {
  assert.equal(stripText([['have', 1], ['read', 1], ['have', 2], ['read', 2], ['have', 3], ['have', 5], ['next', 6]]), 'Books: have 1 to 3, 5; next 6; read 1, 2');
});
test('changing one field changes nothing else', () => {
  const at = { apart: '', me: 'ann', genre: 'LitRPG', fin: [2, 3] };
  assert.deepEqual(fieldChange('note', ' lent ', at), { note: 'lent' });
  assert.deepEqual(fieldChange('note', ' ', at), { note: null });
  assert.deepEqual(fieldChange('on', '4', at), { on: 4 });
  assert.deepEqual(fieldChange('on', '', at), { on: null });
  assert.deepEqual(fieldChange('genre', 'LitRPG', at), { genre: null });   // what Amazon says anyway
  assert.deepEqual(fieldChange('genre', 'DIY', at), { genre: 'DIY' });
  assert.deepEqual(fieldChange('status', 'auto', at), { status: null });
  assert.deepEqual(fieldChange('status', 'finished', at), { status: 'finished', fin: [2, 3] });
  assert.deepEqual(fieldChange('status', 'finished', { ...at, fin: null }), { status: 'finished' });   // a single book
});
test('where I stopped: book and chapter are kept together, with the day', () => {
  const at = { apart: '', me: 'ann', genre: '', fin: null, stop: null, reading: 3, today: '2026-12-21' };
  assert.deepEqual(fieldChange('stopc', ' 12 ', at), { stop: { b: 3, c: '12', d: '2026-12-21' } });   // the book it must be
  assert.deepEqual(fieldChange('stopc', '12', { ...at, reading: null }), { stop: { b: null, c: '12', d: '2026-12-21' } });   // a single book
  assert.deepEqual(fieldChange('stopb', '4', at), { stop: { b: 4, c: '', d: '2026-12-21' } });
  const stop = { b: 4, c: '12', d: '2026-01-01' };
  assert.deepEqual(fieldChange('stopc', '13', { ...at, stop }), { stop: { b: 4, c: '13', d: '2026-12-21' } });
  assert.deepEqual(fieldChange('stopb', '', { ...at, stop }), { stop: { b: null, c: '12', d: '2026-12-21' } });
  assert.deepEqual(fieldChange('stopc', '', { ...at, stop: { ...stop, b: null } }), { stop: null });
});
test('where I stopped, in words', () => {
  assert.equal(stopText({ b: 3, c: '12' }), 'Book 3, chapter 12');
  assert.equal(stopText({ b: 2.5, c: '' }), 'Book 2.5');
  assert.equal(stopText({ b: null, c: '12' }), 'chapter 12');
  assert.equal(stopText({ b: 3, c: 'Epilogue' }), 'Book 3, Epilogue');
  assert.equal(stopText({ b: 3, c: '40%' }), 'Book 3, 40%');
});
test('a status on something that is not mine files it as mine, a note does not', () => {
  const at = { apart: 'undecided', me: 'ann', genre: '', fin: null };
  assert.deepEqual(fieldChange('status', 'dropped', at), { status: 'dropped', 'by:ann': true });
  assert.deepEqual(fieldChange('status', 'auto', at), { status: null });
  assert.deepEqual(fieldChange('note', 'x', at), { note: 'x' });
});
test('ticking a book number: past the run it is added, inside the run the run ends before it', () => {
  assert.deepEqual(tickNumber({}, 3, null), { on: null, rd: [3] });
  assert.deepEqual(tickNumber({ rd: [3] }, 3, null), { on: null, rd: null });
  assert.deepEqual(tickNumber({ on: 5, rd: [7] }, 4, null), { on: 3, rd: null });
  assert.deepEqual(tickNumber({ rd: [9, 2] }, 5, 4), { on: null, rd: [2, 5, 9] });
  assert.deepEqual(tickNumber({}, 4, 4), { on: 3, rd: null });   // Amazon's own read flag
});
test('a card says how many books there are and how far they were read', () => {
  const { progress } = require('../kindle_household/shelves/page/page-items.js');
  const none = { readThrough: null, alsoRead: [], asins: new Set() };
  const s = { have: 17, books: Array(18).fill({}) };
  assert.deepEqual(progress(s, { ...none, n: 19, hi: 17, readThrough: 8, alsoRead: [11] }), { count: '17 of 19 books', read: 'Read through book 8, also 11', part: 9 / 19 });
  assert.deepEqual(progress(s, { ...none, n: 19, hi: 17 }), { count: '17 of 19 books', read: 'Nothing marked read', part: 0 });
  assert.deepEqual(progress(s, { ...none, n: 19, hi: 17, alsoRead: [3] }), { count: '17 of 19 books', read: 'Read book 3', part: 1 / 19 });
  assert.deepEqual(progress({ have: 1, books: [{}] }, { ...none, n: 1, hi: 1, readThrough: 1 }), { count: '1 of 1 book', read: 'Read through book 1', part: 1 });
});
test('a card without book numbers counts the titles, a single book is read or not', () => {
  const { progress } = require('../kindle_household/shelves/page/page-items.js');
  const v = { n: null, hi: null, readThrough: null, alsoRead: [], asins: new Set(['x']) };
  assert.deepEqual(progress({ have: 0, books: [{}, {}] }, v), { count: '2 books', read: 'Read 1', part: 0.5 });
  assert.deepEqual(progress({ book: {}, books: [{}] }, { read: true }), { count: 'Single book', read: 'Read', part: 1 });
  assert.deepEqual(progress({ book: {}, books: [{}] }, { read: false }), { count: 'Single book', read: 'Not marked read', part: 0 });
});
test('ticking a set ticks the books in it, and unticking takes them off again', () => {
  const { tickRange } = require('../kindle_household/shelves/page/page-items.js');
  assert.deepEqual(tickRange({ rda: ['B'] }, 'B', [1, 3], null, false), { on: null, rd: [1, 2, 3], rda: null });
  assert.deepEqual(tickRange({ rd: [2, 7] }, 'B', [1, 3], null, false), { on: null, rd: [1, 2, 3, 7], rda: null });
  assert.deepEqual(tickRange({ rd: [1, 2, 3, 7] }, 'B', [1, 3], null, true), { on: null, rd: [7], rda: null });
  assert.deepEqual(tickRange({ on: 5 }, 'B', [4, 5], null, true), { on: 3, rd: null, rda: null });
});
test('how the books were got: bought or shared is owned, lent now or before is Kindle Unlimited', () => {
  const books = sts => sts.map(st => ({ st }));
  assert.equal(gotBy(books(['P']), ''), true);
  assert.equal(gotBy(books(['P']), 'own'), true); assert.equal(gotBy(books(['O']), 'own'), true); assert.equal(gotBy(books(['P']), 'ku'), false);
  assert.equal(gotBy(books(['A']), 'ku'), true); assert.equal(gotBy(books(['R']), 'ku'), true); assert.equal(gotBy(books(['R', 'A']), 'own'), false);
  assert.equal(gotBy(books(['R', 'P']), 'own'), true); assert.equal(gotBy(books(['R', 'P']), 'ku'), true);
  const audio = [{ st: 'P', bd: 'A' }];
  assert.equal(gotBy(audio, 'audio'), true); assert.equal(gotBy(audio, 'own'), false);   // an Audible book is not an ebook
  assert.equal(gotBy([...audio, { st: 'P' }], 'own'), true); assert.equal(gotBy(books(['P']), 'audio'), false);
});
