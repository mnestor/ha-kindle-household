// Dates as they are shown: 2026-02-18, or February 18, 2026 as Amazon writes it. Anything else is none, so whatever
// comes out can be put into the page as it is.
// pages.py puts this file into the page; tests/page-dates.test.js runs it in node.
const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
function dateParts(d) {
  let m = /^(\d{4})-(\d\d)-(\d\d)$/.exec(d); if (m) return MONTHS[m[2] - 1] ? { y: m[1], m: +m[2], d: +m[3] } : null;
  m = /^([A-Z][a-z]{2})[a-z]*\s+(\d{1,2}),\s+(\d{4})$/.exec(d);
  return m && MONTHS.includes(m[1]) ? { y: m[3], m: MONTHS.indexOf(m[1]) + 1, d: +m[2] } : null;
}
const fmtDate = at => { const p = dateParts(at); return p ? `${MONTHS[p.m - 1]} ${p.d}, ${p.y}` : ''; };
const shortDate = at => { const p = dateParts(at); return p ? `${MONTHS[p.m - 1]} ${p.d}` : ''; };
const dateKey = at => { const p = dateParts(at), two = n => String(n).padStart(2, '0'); return p ? `${p.y}-${two(p.m)}-${two(p.d)}` : '9999'; };   // to sort by; none comes last
const today = () => new Date().toLocaleDateString('en-CA');   // their day, as 2026-12-21
if (typeof module !== 'undefined') module.exports = { fmtDate, shortDate, dateKey, today };
