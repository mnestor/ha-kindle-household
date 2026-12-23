// The Kindle line of a shelf page: getting new books, and the collections that follow the marks.
// The server does the work (now.py); this only asks how it goes. pages.py puts this file into the page;
// tests/page-kindle.test.js runs it in node.
function kindleLine(s) {
  const time = s.at ? new Date(s.at * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : '';
  if (s.what === 'return') return { text: s.state === 'done' || s.state === 'failed' ? s.text : 'Returning a book.', busy: false, bad: s.state === 'failed', again: s.returning ? 3000 : 0 };
  const books = s.what === 'books', going = s.state === 'waiting' || s.state === 'running';
  const text = s.state === 'failed' ? s.text
    : going ? (books ? 'Getting new books. This takes a few minutes.' : s.state === 'running' ? 'Updating the Kindle collections.' : 'The Kindle collections update a minute after your last change.')
    : s.state !== 'done' ? ''
    : books ? `${s.new ? `${s.new} new book${s.new === 1 ? '' : 's'}` : 'No new books'}, checked ${time}` : `Kindle collections updated ${time}`;
  return { text, busy: going && books, bad: s.state === 'failed', again: going || s.returning ? 5000 : 0 };
}

// ask(body or undefined) -> status; show(line); arrived(status) after a search that ended while the page was open;
// returned(back) once a book asked for here was given back, or not.
function createKindle({ ask, show, arrived, returned = () => {}, later = setTimeout, stop = clearTimeout }) {
  let timer = null, searching = false, returning = false, turn = 0;
  async function look(body) {
    const mine = ++turn; stop(timer);
    let s;
    try { s = await ask(body); } catch (e) {
      if (mine !== turn) return;
      if (body && body.return) { returning = false; returned({ ok: false, text: e.message }); }
      else if (body) show({ text: e.message, busy: false, bad: true });
      else if (searching || returning) timer = later(look, 5000);   // the connection may only be away for a moment
      return;
    }
    if (mine !== turn) return;
    const line = kindleLine(s); show(line);
    if (line.again) timer = later(look, line.again);
    if (searching && !line.busy && s.what === 'books' && s.state === 'done') arrived(s);
    searching = line.busy;
    if (returning && !s.returning) { returning = false; returned(s.back || { ok: false, text: s.text }); }
  }
  return { look: () => look(), giveBack: (asin, sure) => { returning = true; return look({ return: asin, sure }); }, getBooks: () => { show({ text: 'Getting new books.', busy: true, bad: false }); return look({ want: 'books' }); } };
}
if (typeof module !== 'undefined') module.exports = { kindleLine, createKindle };
