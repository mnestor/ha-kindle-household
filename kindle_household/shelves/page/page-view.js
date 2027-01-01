// What a series' row says: Amazon's data together with the reader's marks. counts.py works out the same kinds for
// Home Assistant; tests/test_counts.py holds the two against each other.
// pages.py puts this file into the page.
const placeOfMine = typeof standing !== 'undefined' ? standing : require('./page-readers.js').standing, notMineText = typeof APART !== 'undefined' ? APART : require('./page-items.js').APART;
const sinceFinished = typeof newSince !== 'undefined' ? newSince : require('./page-finished.js').newSince;
function seriesView(s, { mark: o, own, me, other, shortDate, fmtDate }) {
  const n = s.n || null;
  const hi = s.hi || null;
  const manual = (o.on != null && o.on !== '');
  const base = manual ? Number(o.on) : (s.rt != null ? Number(s.rt) : null);  // finished through (user-set, else Amazon's read flag)
  const marks = new Set(o.rd || []);                                          // books ticked by hand
  const asins = new Set(o.rda || []);
  let cur = base;                                                             // hand-ticked books extend the run
  for (let probe = (cur == null ? 0 : cur) + 1; marks.has(probe); probe++) cur = probe;
  const status = o.status || 'auto';
  const at = placeOfMine(own, me, o);
  let kind, pillText, pillClass;
  const waits = s.st === 'wait';   // Amazon was not asked about this series yet: nothing is known about what comes next
  // Which book is next for the reader?
  const readThrough = (cur != null && cur > 0) ? cur : null;
  const fromMarks = readThrough != null && (base == null || readThrough > base);
  const alsoRead = Array.from(marks).filter(m => readThrough == null || m > readThrough).sort((a, b) => a - b);
  const nextForReader = readThrough != null ? readThrough + 1 : (hi != null ? hi + 1 : 1);
  const haveNext = readThrough != null && (s.pos[String(nextForReader)] != null);
  const pre = s.pre || {};
  const coming = s.coming || null;
  // first released book above what they have (skips announced pre-orders)
  let nextOut = null;
  if (hi != null && n && !waits) { for (let i = hi + 1; i <= n; i++) { if (!pre[String(i)]) { nextOut = i; break; } } }
  let nextOutR = null;   // same thing, but counted from what they have read
  if (readThrough != null && n && !waits) { for (let i = readThrough + 1; i <= n; i++) { if (!pre[String(i)]) { nextOutR = i; break; } } }

  const back = status === 'finished' ? sinceFinished(s, o.fin) : null;
  if (at.apart) { kind = at.apart; pillText = notMineText[kind] || other + '’s'; pillClass = 'other'; }
  else if (o.hidden) { kind = 'hidden'; pillText = 'Hidden'; pillClass = 'plain'; }
  else if (status === 'dropped') { kind = 'dropped'; pillText = 'Dropped'; pillClass = 'plain'; }
  else if (status === 'paused') { kind = 'paused'; pillText = 'Paused'; pillClass = 'plain'; }
  else if (back) { kind = back.out ? 'next' : 'caught'; pillText = `New: Book ${back.num} ${back.out ? 'is out' : 'announced'}`; pillClass = back.out ? 'next' : 'soon'; }
  else if (status === 'finished') { kind = 'finished'; pillText = 'Finished'; pillClass = 'done'; }
  else if (s.active) { kind = 'borrow'; pillText = 'Borrowed now'; pillClass = 'borrow'; }
  else if (readThrough != null && haveNext) { kind = 'next'; pillText = `Book ${nextForReader} on your Kindle`; pillClass = 'next'; }
  else if (readThrough != null && nextOutR) { kind = 'next'; pillText = `Book ${nextOutR} is out`; pillClass = 'next'; }
  else if (waits) { kind = 'unknown'; pillText = 'Not checked yet'; pillClass = 'plain'; }
  else if (s.st === 'next' && nextOut) { kind = 'next'; pillText = `Book ${nextOut} is out`; pillClass = 'next'; }
  else if (s.st === 'caught' && coming) { kind = 'caught'; pillText = `Book ${coming.num} · ${shortDate(coming.date) || 'announced'}`; pillClass = 'soon'; }
  else if (s.st === 'caught') { kind = 'caught'; pillText = 'Caught up'; pillClass = 'caught'; }
  else if (s.st === 'unknown') { kind = 'unknown'; pillText = `Have ${s.have}`; pillClass = 'plain'; }
  else { kind = 'unnum'; pillText = `${s.books.length} unnumbered`; pillClass = 'plain'; }

  // "where am I" sentence
  const parts = [];
  if (hi != null) parts.push(`Have <b>${s.have}</b>${n ? ` of <b>${n}</b>` : ''}${s.unnum ? ` <span class="dim">(+${s.unnum} unnumbered)</span>` : ''}`);
  else parts.push(`<b>${s.books.length}</b> unnumbered ${s.books.length === 1 ? 'volume' : 'volumes'}${n ? ` <span class="dim">· ${n} published</span>` : ''}`);
  if (readThrough != null) {
    const src = fromMarks ? ' <span class="dim">(your marks)</span>' : (manual ? '' : ' <span class="dim">(Amazon read flag)</span>');
    parts.push(`finished through <b>Book ${readThrough}</b>${src}`);
    if (waits && !haveNext) parts.push('<span class="dim">what comes next is not checked yet</span>');
    else if (n && readThrough >= n) parts.push('<span class="dim">caught up</span>');
    else parts.push(`next: <b>Book ${nextForReader}</b>${haveNext ? ' <span class="dim">(you have it)</span>' : (pre[String(nextForReader)] ? ` <span class="dim">(coming ${fmtDate(pre[String(nextForReader)]) || 'soon'})</span>` : (n && nextForReader <= n ? ' <span class="dim">(not grabbed yet)</span>' : ' <span class="dim">(not out yet)</span>'))}`);
  } else if (hi != null) {
    const more = s.out || 0;
    parts.push(`latest you have: <b>Book ${hi}</b>${more ? ` · <b>${more}</b> more out` : ''}`);
    if (coming) parts.push(`<span class="dim">Book ${coming.num} coming ${fmtDate(coming.date) || 'soon'}</span>`);
  }
  if (alsoRead.length) parts.push(`<span class="dim">also read ${alsoRead.join(', ')}</span>`);
  if (s.gaps && s.gaps.length) parts.push(`<span class="dim">missing ${s.gaps.length === 1 ? 'book' : 'books'} ${s.gaps.slice(0, 6).join(', ')}${s.gaps.length > 6 ? '…' : ''}</span>`);
  const where = parts.join(' · ');
  return { ...at, kind, pillText, pillClass, back, where, readThrough, manual, fromMarks, marks, asins, alsoRead, nextForReader, nextOut, nextOutR, coming, pre, n, hi, hidden: !!o.hidden, note: o.note || '', stars: o.stars || 0 };
}
if (typeof module !== 'undefined') module.exports = { seriesView };
