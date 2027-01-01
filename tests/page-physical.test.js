// The sheet of printed books: a search goes to the app and is waited for, and what it found can be added.
const test = require('node:test'), assert = require('node:assert/strict');
const { printedFacts, printedHtml, createPrinted } = require('../kindle_household/shelves/page/page-physical.js');
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);

test('a book says which series it is in and when it came out', () => {
  assert.equal(printedFacts({ s: 'The Road', p: 2, year: '2019' }), 'Book 2 of The Road · 2019');
  assert.equal(printedFacts({ s: 'The Road', p: null }), 'Book ? of The Road');
  assert.equal(printedFacts({}), 'Not in a series');
});

test('what the search found can be added, once; what is added can be taken off', () => {
  const two = { id: 5, t: 'Two <b>', au: 'Kim', s: 'Road', p: 2 }, one = { id: 4, t: 'One', au: 'Kim' };
  const html = printedHtml({ books: [one], found: { q: 'road', books: [two, one] }, words: 'road' }, esc);
  assert.match(html, /data-printed="add" data-id="5"/); assert.doesNotMatch(html, /data-printed="add" data-id="4"/);
  assert.match(html, /<span class="pr-added">Added<\/span>/); assert.match(html, /data-printed="remove" data-id="4"/);
  assert.doesNotMatch(html, /<b>'/); assert.match(html, /Two &#60;b&#62;/);
  assert.match(printedHtml({ books: [], found: { q: 'old', books: [two] }, words: 'new' }, esc), /Add the books you have on paper/);   // an answer to another search is not shown
  assert.match(printedHtml({ books: [], found: { q: 'x', books: [] }, words: 'x' }, esc), /Hardcover has nothing/);
  assert.match(printedHtml({ books: [], found: { error: 'No token <here>' }, words: 'x' }, esc), /No token &#60;here&#62;/);
});

test('a search waits for the answer to itself, and a book added is told to the shelf', async () => {
  const heard = {}, box = { innerHTML: '', open: false, showModal() { this.open = true; }, close() { this.open = false; }, querySelector: () => null, addEventListener: (k, f) => { heard[k] = f; } };
  let answer = { books: [], found: { at: 1, q: 'old', books: [] } };
  const sent = [], told = [];
  let gets = 0;
  const p = createPrinted({ box, esc, wait: async () => {}, changed: (id, added) => told.push([id, added]),
    get: async () => { if (++gets === 3) answer = { books: [], found: { at: 2, q: 'road', books: [{ id: 5, t: 'Two' }] } }; return answer; },   // the app answers after a while
    post: async body => { sent.push(body); return body.find ? { asked: 2 } : { books: [{ id: 5, t: 'Two' }], found: answer.found }; } });
  await p.open(); assert.equal(box.open, true);
  await p.find('road');
  assert.deepEqual(sent, [{ find: 'road' }]); assert.match(box.innerHTML, /data-printed="add" data-id="5"/);
  const button = id => ({ target: { closest: s => s === '[data-printed]' ? { dataset: { printed: 'add', id: String(id) }, disabled: false } : null } });
  await heard.click(button(5));
  assert.deepEqual(sent.at(-1), { add: 5 }); assert.deepEqual(told, [[5, true]]); assert.match(box.innerHTML, /In print here/);
});
