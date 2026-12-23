// A shelf that is open while the library is read: what the page says meanwhile, which numbers it can give already,
// and how new data comes in without moving what somebody looks at. progress.py is the other end.
// pages.py puts this file into the page; tests/page-sync.test.js runs it in node.

// s: {state, stage, done, total, first, why}; watched: the page was open while it ran. null when there is nothing to say.
// count is apart from text, so a screen reader hears each stage once and not every number.
function syncLine(s, watched) {
  if (!s) return null;
  const line = more => ({ text: '', count: '', busy: false, bad: false, retry: false, ...more });
  if (s.state === 'running') {
    const lead = s.first && s.stage !== 'library' ? 'Your books are here and can be filed. ' : '';
    return line({ busy: true, count: s.total ? `${s.done} of ${s.total}` : '', text: s.stage === 'library' ? (s.first ? 'Reading your library for the first time.' : 'Checking your library.')
      : lead + ({ series: 'Looking up what comes next in each series.', genres: 'Looking up genres.' }[s.stage] || 'Adding covers, descriptions and suggestions.') });
  }
  if (s.state === 'done') return watched ? line({ text: s.first ? 'Your library is complete.' : 'Your library is up to date.' }) : null;
  // A later one that failed is said in Settings: the shelf has everything from the week before.
  if (s.state !== 'failed' || !(s.first || watched)) return null;
  return s.why === 'signin' ? line({ bad: true, text: 'Amazon ended the sign-in before everything was read. Connect Amazon again in Settings.' })
    : line({ bad: true, retry: s.first, text: s.first ? 'The library could not be read to the end.' : 'The library could not be checked. The shelf shows what was there before.' });
}

// lost: ids of the readers whose sign-in stopped working. The library is read with the first reader's; the others' only bring what is theirs.
function lostText(lost, readers) {
  if (!lost.length) return '';
  if (lost.length > 1) return 'Both Amazon sign-ins were lost, so no new books come in and reading places are not up to date.';
  const { id, name } = readers.find(r => r.id === lost[0]);
  return `${name}’s Amazon sign-in was lost, so ${id === readers[0].id ? 'no new books come in.' : 'their reading places and Kindle collections are not up to date.'}`;
}

// What the list says instead of books, while there are none at all.
function nothingYet(s) {
  if (!s || s.state === 'idle') return '';
  if (s.state === 'done') return 'Amazon shows no Kindle books on this account.';
  if (s.state === 'running') return '<b>Your books appear here in a few minutes.</b><br>You can leave this page. The reading goes on without it.';
  return s.why === 'signin' ? 'No books yet. Amazon has to be connected again first.<br><a class="btn" href="settings">Open Settings</a>' : 'No books yet. Press “Try again” above to read the library once more.';
}

// Which numbers would be wrong now: 'all' before there are books, 'next' while a first sync has not looked up every series.
const uncounted = (s, books) => !s || s.state === 'idle' || s.state === 'done' ? '' : !books ? 'all' : s.first && ['library', 'series'].includes(s.stage) ? 'next' : '';

// rows: [{key, top, bottom}] of what is on screen, from the top down; open and focused: keys or null. Returns the order in which
// to look for a row that is still there after drawing, which then goes back to where it was.
function anchors(rows, { open, focused, from, to }) {
  const seen = rows.filter(r => r.bottom > from && r.top < to), first = k => seen.filter(r => r.key === k);
  return [...new Set([...first(focused), ...first(open), ...seen])];
}
if (typeof module !== 'undefined') module.exports = { syncLine, nothingYet, uncounted, anchors, lostText };
