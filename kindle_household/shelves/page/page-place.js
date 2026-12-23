// Where the reader is in a book, as places.py found it: at = {l: location, d: day it moved, pc: percent, sure}.
// pages.py puts this file into the page; tests/page-place.test.js runs it in node.
const ROUGHLY = [[10, 'just started'], [37, 'about a quarter in'], [63, 'about halfway'], [88, 'about three quarters in'], [100, 'near the end']];
// Without a finished book of the same series the length is off by a fifth now and then, too much for a number.
const placeText = at => `location ${at.l}` + (at.pc == null ? '' : at.sure ? `, about ${at.pc}%` : `, ${ROUGHLY.find(([to]) => at.pc <= to)[1]}`);

// The book of a series they are in: the one that moved last, else the furthest along the series.
function placeIn(books, isRead) {
  const open = books.filter(b => b.at && !isRead(b));
  return open.sort((a, b) => (b.at.d || '').localeCompare(a.at.d || '') || (b.p ?? -1) - (a.p ?? -1))[0] || null;
}
// Pausing notes that place as the stopping place, unless there is one. whereAt(key) -> {b, c} or null.
function pausedAt(changes, whereAt, stopOf, today) {
  return Object.fromEntries(Object.entries(changes).map(([k, f]) => {
    const at = f.status === 'paused' && !('stop' in f) && !stopOf(k) ? whereAt(k) : null;
    return [k, at ? { ...f, stop: { ...at, d: today } } : f];
  }));
}
if (typeof module !== 'undefined') module.exports = { placeText, placeIn, pausedAt };
