const stands = typeof standing !== 'undefined' ? standing : require('./page-readers.js').standing;
// What a single book's row says, which filters show it, and what one changed field means as marks.
// Series and single books are the same kind of row. pages.py puts this file into the page;
// tests/page-items.test.js runs it in node.

const APART = { unfiled: 'Nobody’s yet', ignored: 'Ignored' };   // undecided: whose it is says more

// mark: the book's own marks; own: whose it is; read: ticked, or flagged by Amazon.
function bookView(b, { mark, own, read, me, other }) {
  const hidden = !!mark.hidden, at = stands(own, me, mark);
  const [kind, pillText, pillClass] = at.apart ? [at.apart, APART[at.apart] || other + '’s', 'other']
    : hidden ? ['hidden', 'Hidden', 'plain']
    : mark.status === 'dropped' ? ['dropped', 'Dropped', 'plain']
    : mark.status === 'finished' ? ['finished', 'Finished', 'done']
    : b.st === 'A' ? ['borrow', 'Borrowed now', 'borrow']
    : read ? ['book', 'Read', 'caught'] : ['book', 'Single book', 'plain'];
  return { ...at, kind, pillText, pillClass, hidden, read, note: mark.note || '', stars: mark.stars || 0, pre: {} };
}

// The filters. 'all' is the one called Reading: what is theirs and not put away. Searching from there covers everything.
// "Borrowed now" is not one of them: it lists books (page-loans.js).
// text: what is searched; had: the second reader has or had it; under: which other filters fit, by name.
// The same as SHELF in away.py.
const AWAY = ['finished', 'paused', 'dropped'];
// got: 'own' (an ebook bought, or shared in the family), 'ku' (Kindle Unlimited, lent now or before), 'audio' (an audiobook,
// from Audible) or 'print' (a printed book of the household, physical.py). A series with some of each fits each.
const WAYS = { own: b => ['P', 'O'].includes(b.st) && !b.ph && b.bd !== 'A', ku: b => ['A', 'R'].includes(b.st), audio: b => b.bd === 'A', print: b => !!b.ph };
const gotBy = (books, got) => !got || books.some(WAYS[got]);
function isShown(v, { filter, q, genre, narrow, got }, { text, itsGenre, had, under, books }) {
  const t = q.trim().toLowerCase();
  if (t && !text.toLowerCase().includes(t)) return false;
  if (genre && itsGenre !== genre) return false;
  if (!gotBy(books || [], got)) return false;
  if (filter === 'all' && t) return true;
  if (v.apart) return filter === v.apart && (filter !== 'unfiled' || !narrow || (narrow === 'yes') === !!had);
  if (['unfiled', 'undecided', 'ignored'].includes(filter)) return false;
  if (filter === 'hidden') return v.hidden;
  if (v.hidden) return false;
  if (AWAY.includes(v.kind)) {
    // Paused, but still on a Kindle: that has to go back some day.
    return filter === v.kind || (filter === 'shared' && !!under.shared) || (v.kind === 'paused' && filter === 'kindle' && !!under.kindle);
  }
  return filter === 'all' || !!under[filter];
}
// The numbers a reader skipped. One they ticked, or that is below a "finished through" of their own, was read elsewhere.
const missingOf = (s, v) => (s.gaps || []).filter(n => !v.marks.has(n) && !(v.manual && n <= v.readThrough));
const bookMatches = (b, v, asked) => isShown(v, asked, { text: b.t + ' ' + b.au, itsGenre: asked.bookGenre || '', had: b.sd || b.sh, books: [b],
  under: { single: true, kindle: b.sd, shared: v.own === 'both' } });
const seriesMatches = (s, v, asked) => isShown(v, asked, { text: [s.t, s.au, ...s.books.map(b => b.t)].join(' '), itsGenre: asked.itsGenre, had: s.had, books: s.books,
  under: { next: v.kind === 'next', caught: v.kind === 'caught', soon: v.coming, kindle: s.onk > 0, shared: v.own === 'both',
    started: s.have === 1 && s.hi === 1 && s.n > 1, gaps: !!(s.gaps || []).length && missingOf(s, v).length > 0 } });

// The strip of numbers for a screen reader: its colours and shapes say nothing there. cells: [what it is, number].
const runs = list => list.reduce((all, i) => { const last = all[all.length - 1]; if (last && last[1] === i - 1) last[1] = i; else all.push([i, i]); return all; }, [])
  .map(([a, b]) => a === b ? a : b === a + 1 ? `${a}, ${b}` : `${a} to ${b}`).join(', ');
function stripText(cells) {
  const by = new Map();
  for (const [what, i] of cells) by.set(what, [...(by.get(what) || []), i]);
  const read = by.get('read'); by.delete('read');   // last: the others say what there is
  if (read) by.set('read', read);
  return 'Books: ' + [...by].map(([what, list]) => `${what} ${runs(list)}`).join('; ');
}

// How many books, and how far they were read. part: 0 to 1, for the bar.
function progress(s, v) {
  if (s.book) return { count: 'Single book', read: v.read ? 'Read' : 'Not marked read', part: v.read ? 1 : 0 };
  const total = Math.max(v.n || 0, v.hi || 0), books = n => n === 1 ? 'book' : 'books';
  if (!total || v.hi == null) {   // no numbers to go by, only titles
    const done = v.asins.size, of = Math.max(total, s.books.length);
    if (v.readThrough == null && !v.alsoRead.length) return { count: total ? `${s.books.length} of ${total} ${books(total)}` : `${s.books.length} ${books(s.books.length)}`, read: done ? `Read ${done}` : 'Nothing marked read', part: Math.min(1, done / of) };
  }
  const also = v.alsoRead.join(', '), through = v.readThrough;
  const read = through != null ? `Read through book ${through}${also && `, also ${also}`}` : also ? `Read ${books(v.alsoRead.length)} ${also}` : 'Nothing marked read';
  return { count: `${v.hi == null ? s.books.length : s.have} of ${total} ${books(total)}`, read, part: Math.min(1, ((through || 0) + v.alsoRead.length) / total) };
}

// Where the reader stopped. The chapter is free text: "12", "Epilogue", "40%".
const stopText = ({ b, c }) => [b != null && `Book ${b}`, /^\d+$/.test(c) ? `chapter ${c}` : c].filter(Boolean).join(', ');

// One field of an opened row, as marks. genre: what Amazon says; fin: how far a series is now, null for a book;
// stop: where they stopped as marked so far; reading: the book of a series a chapter must be in, if nobody says.
function fieldChange(name, value, { apart, me, genre, fin, stop, reading, today }) {
  const text = value.trim() || null;
  if (name === 'on') return { on: text === null ? null : Math.max(0, Math.floor(Number(text))) };
  if (name === 'stopb' || name === 'stopc') {
    const b = name === 'stopb' ? (text === null ? null : Number(text)) : stop ? stop.b : reading, c = name === 'stopc' ? text || '' : stop ? stop.c : '';
    // Emptying the chapter of a book nobody named must not leave the guess behind.
    return { stop: (b == null && !c) || (!stop && !text) ? null : { b: b ?? null, c, d: today } };
  }
  if (name === 'genre') return { genre: text === genre ? null : text };
  if (name !== 'status') return { [name]: text };
  const status = text === 'auto' ? null : text;
  // Left where it is, its status would count for nobody.
  return { status, ...(status === 'finished' && fin && { fin }), ...(status && apart && { ['by:' + me]: true }) };
}

// "I read this one" for a numbered book: print, another app, borrowed. flagged: Amazon's own "read through".
function tickNumber({ on, rd }, num, flagged) {
  const set = new Set(rd || []), base = on ?? flagged ?? null;
  let through = on ?? null;
  if (set.has(num)) set.delete(num);
  else if (base !== null && num <= base) {   // un-reading something the run already covered
    through = num - 1;
    for (const m of [...set]) if (m >= num) set.delete(m);
  } else set.add(num);
  return { on: through, rd: set.size ? [...set].sort((a, b) => a - b) : null };
}
// The same for a set, which is several numbers at once. asin: a tick from when it had none. was: whether it showed as read.
function tickRange({ on, rd, rda }, asin, [first, last], flagged, was) {
  const now = { on: on ?? null, rd: rd || null }, rest = (rda || []).filter(a => a !== asin);
  for (let i = last; i >= first; i--) {
    const through = now.on ?? flagged ?? null, read = (now.rd || []).includes(i) || through !== null && i <= through;
    if (read === was) Object.assign(now, tickNumber(now, i, flagged));
  }
  return { ...now, rda: rest.length ? rest : null };
}
if (typeof module !== 'undefined') module.exports = { APART, gotBy, bookView, bookMatches, seriesMatches, stripText, fieldChange, tickNumber, tickRange, stopText, progress, missingOf };
