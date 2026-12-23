// "Group by", and the guess that fills in "Part of a series". pages.py puts this file into the page;
// tests/page-groups.test.js runs it in node.
const KINDS = [['borrow', 'Borrowed now'], ['next', 'Next book is out'], ['caught', 'Caught up'], ['finished', 'Finished'], ['paused', 'Paused'], ['dropped', 'Dropped'], ['hidden', 'Hidden'],
  ['unfiled', 'Nobody’s yet'], ['undecided', 'Undecided'], ['ignored', 'Ignored'], ['unknown', 'Series length unknown'], ['unnum', 'Unnumbered'], ['book', 'Single books']];

// Amazon lists co-authors and narrators after the author, and writes "J.N." and "J. N." for the same person.
const firstAuthor = au => (au || '').split(/[;,]/)[0].trim();
const authorKey = au => firstAuthor(au).toLowerCase().replace(/[^\p{L}\p{N}]/gu, '');

// "The Atlantis Ship" stands under A, as in a library.
const sortTitle = t => t.replace(/^(?:the|an?)\s+(?=\S)/i, '');
const byTitle = (a, b) => sortTitle(a).localeCompare(sortTitle(b)) || a.localeCompare(b);

// rows: {au, genre, kind, ...} in the order they should keep. -> [{label, rows}]
function groupRows(rows, by) {
  if (!rows.length) return [];
  if (!by) return [{ label: '', rows }];
  const groups = new Map();
  const put = (key, label, r) => { if (!groups.has(key)) groups.set(key, { label, rows: [] }); groups.get(key).rows.push(r); };
  if (by === 'author') {
    rows.forEach(r => put(authorKey(r.au), firstAuthor(r.au) || 'No author', r));
    const none = groups.get(''); groups.delete('');
    return [...groups.values()].sort((a, b) => a.label.localeCompare(b.label)).concat(none || []);
  }
  if (by === 'genre') {
    rows.forEach(r => put(r.genre || '', r.genre || 'No genre', r));
    const none = groups.get(''); groups.delete('');
    return [...groups.values()].sort((a, b) => b.rows.length - a.rows.length || a.label.localeCompare(b.label)).concat(none || []);
  }
  const labels = new Map(KINDS);
  rows.forEach(r => put(labels.has(r.kind) ? r.kind : '', labels.get(r.kind) || 'Other', r));
  return [...KINDS.map(([k]) => k), ''].map(k => groups.get(k)).filter(Boolean);
}

// A series the title names, by the same author: the name alone also fits other people's series.
function guessPlace(title, au, series) {
  const plain = t => ' ' + (t || '').toLowerCase().replace(/[^\p{L}\p{N}]+/gu, ' ').trim() + ' ';
  const named = series.filter(s => authorKey(au) && authorKey(s.au) === authorKey(au) && plain(title).includes(plain(s.t)));
  const best = named.sort((a, b) => b.t.length - a.t.length)[0];
  const number = title.match(/\b(?:book|vol(?:ume)?|part)\b\.?\s*(\d+(?:\.\d+)?)(?!\s*(?:-|–|—|to\b)\s*\d)(?![\d.]*\d)/i);
  return { s: best ? best.t : '', n: number ? Number(number[1]) : null };
}
// Whether a page's data already shows every single book where the marks put it.
function settled(doc, overrides) {
  const placed = a => !!(overrides[a] || {}).in;
  return !doc.standalone.some(b => [b.a, ...(b.also || [])].some(placed)) && !doc.series.some(s => s.books.some(b => b.pl && !placed(b.a)));
}
if (typeof module !== 'undefined') module.exports = { byTitle, groupRows, guessPlace, firstAuthor, settled };
