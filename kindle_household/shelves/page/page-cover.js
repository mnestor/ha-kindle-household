// Which cover stands for a series: cv maps book number (or '*', the newest book of a series without
// numbers) to an image, wanted lists the numbers the reader is waiting for, best first.
function coverPos(cv, wanted) {
  if (!cv) return null;
  const want = wanted.filter(p => p != null);
  const exact = want.find(p => cv[String(p)]);
  if (exact != null) return String(exact);
  const have = Object.keys(cv).filter(p => p !== '*').sort((a, b) => a - b);
  const before = have.filter(p => !want.length || Number(p) <= want[0]);
  return before.at(-1) ?? have[0] ?? (cv['*'] ? '*' : null);
}
if (typeof module !== 'undefined') module.exports = { coverPos };
