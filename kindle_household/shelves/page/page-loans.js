// "Borrowed now": one row per borrowed book instead of per series, what can go back first.
// pages.py puts this file into the page; tests/page-loans.test.js runs it in node.
// Done with, so it can go back. Not a paused one: that is to be read on some day.
const PUT_AWAY = ['finished', 'dropped', 'hidden', 'ignored'];

// items: {s, v} as the page has them, those of the other reader and nobody's too: the account has one limit.
// -> [{label, rows: [{b, s, v}]}], longest borrowed first
function loansOf(items, { q, genre, genreOf, isRead, other }) {
  const t = q.trim().toLowerCase(), found = new Map();
  for (const { s, v } of items) for (const b of s.books) {
    if (b.st !== 'A' || found.has(b.a) || (genre && genreOf(s) !== genre)) continue;
    if (t && ![b.t, s.t, s.au].join(' ').toLowerCase().includes(t)) continue;
    const group = v.notMine ? other + '’s' : v.kind === 'unfiled' ? 'Nobody’s yet' : PUT_AWAY.includes(v.kind) || isRead(s, v, b) ? 'Done with' : 'Not finished';
    found.set(b.a, { b, s, v, group });
  }
  const rows = [...found.values()].sort((x, y) => (x.b.d || '').localeCompare(y.b.d || ''));
  return ['Done with', 'Not finished', 'Nobody’s yet', other + '’s'].map(label => ({ label, rows: rows.filter(r => r.group === label) })).filter(g => g.rows.length);
}
if (typeof module !== 'undefined') module.exports = { loansOf };
