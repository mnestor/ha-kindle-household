// Dates as they are shown. They come from Amazon's pages or an uploaded database, so nothing but a date may come out.
const test = require('node:test'), assert = require('node:assert/strict');
const { fmtDate, shortDate, dateKey } = require('../kindle_household/shelves/page/page-dates.js');

test('both ways a date is written come out the same', () => {
  assert.equal(fmtDate('2026-02-18'), 'Feb 18, 2026'); assert.equal(fmtDate('February 18, 2026'), 'Feb 18, 2026'); assert.equal(fmtDate('Feb 8, 2026'), 'Feb 8, 2026');
  assert.equal(shortDate('February 18, 2026'), 'Feb 18'); assert.equal(dateKey('February 8, 2026'), '2026-02-08');
});
test('anything else is no date', () => {
  for (const bad of ['', null, undefined, 'soon', 'Feb 18, 2026"><img src=q onerror=x>', '<b>Feb 18, 2026', 5]) { assert.equal(fmtDate(bad), ''); assert.equal(shortDate(bad), ''); assert.equal(dateKey(bad), '9999'); }
});
