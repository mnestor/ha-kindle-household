// Who reads a series or book. Everybody answers for themselves only: a mark of their own, `by:ann`, says it is theirs, and
// `ignored` that it is not. pages.py puts this file into the page; tests/page-readers.test.js runs it in node.
const BY = 'by:';
const named = fields => Object.keys(fields || {}).filter(f => f.startsWith(BY)).map(f => f.slice(BY.length));

// x: the row. It also has the readers of its books, or of its other editions: they may have been filed before they became one.
// Without any marks (no connection) the page's own answer counts.
const partsOf = x => (x.books ? x.books.map(b => b.a) : x.also || []);
function readersOf(marks, key, x) {
  if (!Object.keys(marks).length) return x.by || [];
  return [...new Set([key, ...partsOf(x)].flatMap(k => named(marks[k])))];
}

// What it is to `me`. own: a reader's id, 'both' or ''; mark: my own marks on it. apart: '' when it is mine, else
// 'unfiled' (nobody's), 'undecided' (somebody else's) or 'ignored'. counts.py has the same.
function standing(own, me, mark) {
  const mine = own === me || own === 'both', ignored = !mine && !!(mark.ignored || mark.hidden);
  const apart = mine ? '' : ignored ? 'ignored' : own ? 'undecided' : 'unfiled';
  return { own, apart, ignored, unfiled: apart === 'unfiled', notMine: !!own && !mine, toSort: apart === 'unfiled' || apart === 'undecided' };
}

const SHELF_ACTIONS = ['mine', 'ignore', 'later'];
// The marks for one of them; null when that is how it is already.
// A status is something of a reader, so it goes when they do. One left from before that rule goes when they come back:
// it is an answer to a question of long ago.
function shelfChange(marks, key, x, action, me) {
  const now = marks[key] || {}, mine = readersOf(marks, key, x).includes(me), away = !mine && !!(now.ignored || now.hidden);
  if (action === 'mine' ? mine : action === 'ignore' ? away : !away) return null;
  const gone = (action === 'later' ? ['ignored', 'hidden'] : action === 'mine' ? ['status', 'ignored', 'hidden'] : ['status', 'hidden']).filter(f => now[f]);
  const fields = { ...(action === 'mine' && { [BY + me]: true }), ...(action === 'ignore' && { ignored: true, ...(mine && { [BY + me]: null }) }), ...Object.fromEntries(gone.map(f => [f, null])) };
  const parts = action === 'ignore' ? partsOf(x).filter(a => a !== key && named(marks[a]).includes(me)) : [];
  return { [key]: fields, ...Object.fromEntries(parts.map(a => [a, { [BY + me]: null }])) };
}

// The buttons that make sense now. v: from standing()
const readerChoices = v => !v.apart ? [['ignore', 'Ignore']] : [['mine', v.own ? 'Mine too' : 'Mine'], v.ignored ? ['later', 'Sort it later'] : ['ignore', 'Ignore']];
// For the borrowed list: a button that lets go of something has no business next to Return.
const claimChoices = v => readerChoices(v).filter(([does]) => does === 'mine');
const whoseIs = (own, { me, other }) => own === 'both' ? `yours and ${other}’s` : own === me ? 'yours' : own ? other + '’s' : 'nobody’s yet';
if (typeof module !== 'undefined') module.exports = { readersOf, standing, shelfChange, SHELF_ACTIONS, readerChoices, whoseIs, claimChoices };
