// Who reads a series or book. Each person's answer is a mark of its own, `by:ann`, so adding yourself never takes
// somebody else off. pages.py puts this file into the page; tests/page-readers.test.js runs it in node.
const BY = 'by:';
const named = fields => Object.keys(fields || {}).filter(f => f.startsWith(BY)).map(f => f.slice(BY.length));

// x: the row. One nobody was named for takes the readers of its books, or of its other editions: they were filed
// before they became one. Without any marks (no connection) the page's own answer counts.
const partsOf = x => (x.books ? x.books.map(b => b.a) : x.also || []);
function readersOf(marks, key, x) {
  if (!Object.keys(marks).length) return x.by || [];
  const own = named(marks[key]);
  return own.length ? own : [...new Set(partsOf(x).flatMap(a => named(marks[a])))];
}

// The marks for adding and removing people; null when that is how it is already.
// me: whose marks these are. A status is something of a reader, so it goes with them. One left from before that rule goes
// when they come back: it is an answer to a question of long ago.
function readerChanges(marks, key, x, { add = [], remove = [], me }) {
  const now = readersOf(marks, key, x);
  if (add.every(p => now.includes(p)) && !remove.some(p => now.includes(p))) return null;
  // Everybody is written down on the row itself: one name there hides what its books say.
  const stay = [...new Set([...now, ...add])].filter(p => !remove.includes(p));
  const fields = Object.fromEntries([...stay.map(p => [BY + p, true]), ...remove.map(p => [BY + p, null])]);
  if ((marks[key] || {}).status && (remove.includes(me) || add.includes(me) && !now.includes(me))) fields.status = null;
  const parts = partsOf(x).filter(a => a !== key).map(a => [a, named(marks[a]).filter(p => remove.includes(p))]).filter(([, gone]) => gone.length);
  return { [key]: fields, ...Object.fromEntries(parts.map(([a, gone]) => [a, Object.fromEntries(gone.map(p => [BY + p, null]))])) };
}

const READER_ACTIONS = {
  mine: (me, them) => ({ add: [me] }), theirs: (me, them) => ({ add: [them] }), both: (me, them) => ({ add: [me, them] }),
  notmine: (me, them) => ({ remove: [me] }), nottheirs: (me, them) => ({ remove: [them] }),
};

// The buttons that make sense now. Taking the other one off is always its own button, with their name on it.
function readerChoices(own, { me, them, other }) {
  if (!them) return [own === me ? ['notmine', 'Not mine'] : ['mine', 'Mine']];   // there is only one reader
  const mine = own === me || own === 'both', theirs = own === them || own === 'both';
  return [mine ? ['notmine', 'Not mine'] : ['mine', theirs ? 'Mine too' : 'Mine'],
    theirs ? ['nottheirs', `Take off ${other}’s shelf`] : ['theirs', mine ? `${other}’s too` : `${other}’s`]];
}
// For the borrowed list. Only adding: a button that takes somebody off has no business next to Return.
const claimChoices = (own, who) => [...readerChoices(own, who).filter(([does]) => READER_ACTIONS[does]().add), ...(own || !who.them ? [] : [['both', 'Both of us']])];
const readBy = (own, { me, other }) => own === 'both' ? `you and ${other}` : own === me ? 'you' : own ? other : 'nobody yet';
if (typeof module !== 'undefined') module.exports = { readersOf, readerChanges, READER_ACTIONS, readerChoices, readBy, claimChoices };
