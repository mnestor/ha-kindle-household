// The household's printed books: found on Hardcover, added, taken off again (physical.py). In a sheet of its own.
// pages.py puts this file into the page; tests/page-physical.test.js runs it in node.

// One book as a search found it, or as it was added: "Book 2 of The Series · 2019".
const printedFacts = b => [b.s ? `Book ${b.p != null ? b.p : '?'} of ${b.s}` : 'Not in a series', b.year].filter(Boolean).join(' · ');

// state: {books: [added], found: {q, books, error, at}, asked, looking, words}
function printedHtml(state, esc) {
  const have = new Set(state.books.map(b => b.id));
  const cover = b => b.img ? `<img class="pr-cover" src="${esc(b.img)}" alt="" loading="lazy">` : '<span class="pr-cover blank" aria-hidden="true"></span>';
  const line = (b, button) => `<li class="pr-book">${cover(b)}<div><b>${esc(b.t)}</b><span class="pr-by">${esc(b.au || '')}</span><span class="pr-facts">${esc(printedFacts(b))}</span></div>${button}</li>`;
  const f = state.found || {};
  const answer = state.looking ? '<p class="pr-note" role="status">Looking on Hardcover…</p>'
    : f.error ? `<p class="pr-note bad" role="status">${esc(f.error)}</p>`
    : f.books && f.q === state.words ? (f.books.length ? `<ul class="pr-list" aria-label="Found on Hardcover">${f.books.map(b => line(b, have.has(b.id) ? '<span class="pr-added">Added</span>' : `<button class="btn go" type="button" data-printed="add" data-id="${b.id}" aria-label="Add ${esc(b.t)}">Add</button>`)).join('')}</ul>` : '<p class="pr-note" role="status">Hardcover has nothing by that name.</p>')
    : '';
  const mine = state.books.length ? `<h3>In print here <span class="dim">${state.books.length}</span></h3><ul class="pr-list">${state.books.map(b => line(b, `<button class="btn" type="button" data-printed="remove" data-id="${b.id}" aria-label="Take ${esc(b.t)} off">Take off</button>`)).join('')}</ul>`
    : '<p class="pr-note">Add the books you have on paper. Their series then show what comes out next, like the Kindle ones.</p>';
  return `<div class="pr-top"><h2 id="printed-title">Printed books</h2><button class="btn" type="button" data-printed="close">Close</button></div>
    <form class="pr-find" data-printed="find"><input type="search" name="q" value="${esc(state.words || '')}" placeholder="Title and author" aria-label="Title and author" autocomplete="off" enterkeyhint="search"><button class="btn" type="submit">Search</button></form>
    ${answer}${mine}`;
}

// box: the <dialog>. get() and post(body) ask api/physical; changed(id, added) is told when a book went in or out, so the shelf can be fetched again.
function createPrinted({ box, get, post, esc, changed, wait = ms => new Promise(r => setTimeout(r, ms)) }) {
  let state = { books: [], found: {}, words: '', looking: false };
  const draw = () => { const had = box.querySelector('input[name=q]'), focused = had && box.ownerDocument && box.ownerDocument.activeElement === had; box.innerHTML = printedHtml(state, esc); if (focused) box.querySelector('input[name=q]').focus(); };
  const take = doc => { state = { ...state, books: doc.books, found: doc.found || {} }; };
  const fail = text => { state = { ...state, looking: false, found: { q: state.words, error: text } }; draw(); };
  async function find(words) {
    state = { ...state, words, looking: true }; draw();
    let asked;
    try { asked = (await post({ find: words })).asked; } catch (e) { fail(e.message); return; }
    for (let i = 0; i < 40; i++) {   // the app answers in a few seconds; it may be busy with something else first
      await wait(i < 10 ? 700 : 1500);
      let doc; try { doc = await get(); } catch (e) { continue; }
      if (state.words !== words) return;   // a newer search took over
      if ((doc.found || {}).at === asked) { take(doc); state.looking = false; draw(); return; }
    }
    fail('Hardcover did not answer in time. Try again.');
  }
  box.addEventListener('submit', e => { e.preventDefault(); const words = (new FormData(e.target).get('q') || '').trim(); if (words) find(words); });
  box.addEventListener('click', async e => {
    const act = e.target.closest('[data-printed]');
    if (!act) { if (e.target === box) box.close(); return; }
    const what = act.dataset.printed, id = Number(act.dataset.id);
    if (what === 'close') { box.close(); return; }
    if (what !== 'add' && what !== 'remove') return;
    act.disabled = true;
    try { take(await post({ [what]: id })); } catch (e) { fail(e.message); return; }
    draw();
    changed(id, what === 'add');
  });
  return {
    find,
    async open() {
      draw(); box.showModal();
      try { take(await get()); draw(); } catch (e) { fail(e.message); }
    },
  };
}
if (typeof module !== 'undefined') module.exports = { printedFacts, printedHtml, createPrinted };
