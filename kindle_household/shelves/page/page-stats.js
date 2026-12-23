// The Stats view: what a reader has read, from their marks and Amazon's read flags. There is no "per month":
// nobody records when a book was finished. pages.py puts this file into the page; tests/page-stats.test.js runs it in node.
const authorOf = typeof firstAuthor !== 'undefined' ? firstAuthor : require('./page-groups.js').firstAuthor;
const authorId = typeof authorKey !== 'undefined' ? authorKey : au => authorOf(au).toLowerCase();

// The numbers and titles somebody has read. A set, because the same book can be ticked, flagged and part of a run.
function booksRead(s, v, isRead) {
  if (s.book) return v.read || v.kind === 'finished' ? 1 : 0;
  const read = new Set(v.marks), all = v.kind === 'finished', through = Math.max(v.readThrough || 0, all && s.hi || 0);
  for (let i = 1; i <= through; i++) read.add(i);
  for (const b of s.books) if (isRead(s, v, b) || (all && b.p == null)) read.add(b.p ?? b.a);
  return read.size;
}

function statsOf(items, { me, genreOf, isRead }) {
  const mine = items.filter(({ v }) => v.own === me || v.own === 'both').map(({ s, v }) => ({ s, v, read: booksRead(s, v, isRead) }));
  const sum = list => list.reduce((n, x) => n + x.read, 0), kind = k => mine.filter(x => !x.s.book && x.v.kind === k).length;
  const by = (keyOf, nameOf) => {
    const groups = new Map();
    for (const x of mine) { const k = keyOf(x.s); if (!groups.has(k)) groups.set(k, { name: nameOf(x.s), list: [] }); groups.get(k).list.push(x); }
    return [...groups.values()].map(({ name, list }) => ({ name, rows: list.length, read: sum(list) })).sort((a, b) => b.read - a.read || b.rows - a.rows || a.name.localeCompare(b.name));
  };
  return { read: sum(mine), series: mine.filter(x => !x.s.book).length, singles: mine.filter(x => x.s.book).length, finished: kind('finished'), dropped: kind('dropped'),
    genres: by(genreOf, s => genreOf(s) || 'No genre'), authors: by(s => authorId(s.au), s => authorOf(s.au)).filter(a => a.name) };
}

const MOST_ROWS = 15;
// all: the names of the tables that show every row.
function statsHtml(d, { titles, esc, all }) {
  if (!d.series && !d.singles) return '<div class="empty">Nothing is filed on this shelf yet, so there is nothing to count.</div>';
  const n = x => x.toLocaleString(), fact = (value, name) => `<div><dt>${name}</dt><dd>${n(value)}</dd></div>`;
  const table = (name, list) => `<section><h2 tabindex="-1" id="stats-${name}">${name}</h2><table class="books"><thead><tr><th>${name === 'Genres' ? 'Genre' : 'Author'}</th><th class="r">Series and singles</th><th class="r">Books read</th></tr></thead><tbody>`
    + (all.has(name) ? list : list.slice(0, MOST_ROWS)).map(g => `<tr><td>${esc(g.name)}</td><td class="r">${n(g.rows)}</td><td class="r">${n(g.read)}</td></tr>`).join('') + `</tbody></table>${list.length > MOST_ROWS && !all.has(name) ? `<button class="btn" type="button" data-all="${name}">Show all ${n(list.length)}</button>` : ''}</section>`;
  return `<div class="stats"><dl>${fact(d.read, 'Books read')}${fact(d.series, 'Series')}${fact(d.finished, 'Series finished')}${fact(d.dropped, 'Series dropped')}${fact(d.singles, 'Single books')}${fact(titles, 'Kindle titles on the account')}</dl>
    <p>Books read are the ones you ticked, the ones Amazon marks as read, and everything in a series you marked finished.</p><div class="stats-by">${table('Genres', d.genres)}${table('Authors', d.authors)}</div></div>`;
}
if (typeof module !== 'undefined') module.exports = { statsOf, statsHtml };
