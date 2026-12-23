// What "Select several" can do to the ticked rows. pages.py puts this file into the page;
// tests/page-bulk.test.js runs it in node.
const ABOUT_ME = typeof SHELF_ACTIONS !== 'undefined' ? SHELF_ACTIONS : require('./page-readers.js').SHELF_ACTIONS;
const BULK_ACTIONS = {
  'dropped': () => ({ status: 'dropped' }),
  'paused': () => ({ status: 'paused' }),
  'finished': () => ({ status: 'finished' }),
  'auto-status': () => ({ status: null }),
  'hide': () => ({ hidden: true }),
  'unhide': () => ({ hidden: null }),
};

// kindOf(key): 'series', 'book' (not part of a series), 'apart' (a series that is not theirs) or 'apart book'.
// finishedAt(key): how far a series is now, noted when it is finished (page-finished.js).
// readers(key, action): the marks for one of SHELF_ACTIONS, null when it is so already (page-readers.js).
// placeIn(key): for 'place', the {s, n} of the series a single book goes into.
function bulkChanges({ keys, action, kindOf, placeIn, finishedAt, readers }) {
  if (action === 'place') {
    const books = [...keys].filter(k => kindOf(k).endsWith('book'));
    return { changes: Object.fromEntries(books.map(k => [k, { in: placeIn(k) }])), skipped: [...keys].length - books.length };
  }
  if (ABOUT_ME.includes(action)) {
    const all = [...keys].map(k => readers(k, action)).filter(Boolean);
    return { changes: Object.assign({}, ...all), skipped: [...keys].length - all.length };
  }
  if (!Object.hasOwn(BULK_ACTIONS, action)) throw new Error('unknown action ' + action);
  const fields = BULK_ACTIONS[action]();
  const changes = {}; let skipped = 0;
  for (const k of keys) {
    const kind = kindOf(k);
    const book = kind.endsWith('book');
    if (book && action === 'paused') { skipped++; continue; }   // nothing to pause in one book
    const apart = kind.startsWith('apart');
    if (apart && action === 'hide') { Object.assign(changes, readers(k, 'ignore')); continue; }   // only what is yours can be hidden
    // Somebody who gives it a status reads it, or did; left where it is it would not seem to react.
    if (apart && fields.status) Object.assign(changes, readers(k, 'mine'));
    changes[k] = { ...changes[k], ...fields, ...(action === 'finished' && !book && { fin: finishedAt(k) }) };
  }
  return { changes, skipped };
}
// A key pressed while rows are ticked: never on ticked rows that are out of sight.
const tickedInView = (picked, shown) => shown.filter(k => picked.has(k));

// Editions of a book are one entry on the page, but each is filed by its own ASIN.
function withEditions(changes, books) {
  const out = { ...changes };
  for (const b of books) if (changes[b.a]) for (const a of b.also || []) out[a] = { ...changes[b.a] };
  return out;
}
if (typeof module !== 'undefined') module.exports = { bulkChanges, tickedInView, withEditions };
