// A finished series steps aside until there is a book the reader did not know of when finishing it.
// pages.py puts this file into the page; tests/page-finished.test.js runs it in node.

// [highest book that is out, highest book known at all]. Two numbers, because an announced book is
// news twice: when it is announced, and when it comes out.
function finishedAt(s) {
  const pre = s.pre || {}, hi = Number(s.hi) || 0;
  let out = Number(s.n) || 0;
  while (out > hi && pre[String(out)] != null) out--;
  return [Math.max(out, hi), Math.max(Number(s.n) || 0, hi, ...Object.keys(pre).map(Number))];
}
// {num, out} of the first new book since then, or null.
function newSince(s, fin) {
  const [out, known] = finishedAt(s), [wasOut, wasKnown] = fin || [Number(s.hi) || 0, Number(s.hi) || 0];
  if (out > wasOut) return { num: Math.min(Math.floor(wasOut) + 1, out), out: true };
  if (known > wasKnown) return { num: Math.min(Math.floor(wasKnown) + 1, known), out: false };
  return null;
}
if (typeof module !== 'undefined') module.exports = { finishedAt, newSince };
