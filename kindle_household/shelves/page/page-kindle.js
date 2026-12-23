// The Kindle line of a shelf page: getting new books, and the collections that follow the marks.
// The server does the work (now.py); this only asks how it goes. pages.py puts this file into the page;
// tests/page-kindle.test.js runs it in node.
const lineOfSync = typeof syncLine !== 'undefined' ? syncLine : require('./page-sync.js').syncLine;
function kindleLine(s, watched) {
  const time = s.at ? new Date(s.at * 1000).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' }) : '';
  const going = s.state === 'waiting' || s.state === 'running';
  if (s.what === 'return') return { text: s.state === 'done' || s.state === 'failed' ? s.text : 'Returning a book.', busy: false, bad: s.state === 'failed', again: s.returning ? 3000 : 0 };
  const sync = lineOfSync(s.sync, watched), later = s.at > ((s.sync || {}).at || 0);
  if (sync && (sync.busy || !going && (sync.retry || !later))) return { ...sync, again: sync.busy || s.returning ? 5000 : 0 };
  const books = s.what === 'books';
  const text = s.state === 'failed' ? s.text
    : going ? (books ? 'Getting new books. This takes a few minutes.' : s.state === 'running' ? 'Updating the Kindle collections.' : 'The Kindle collections update a minute after your last change.')
    : s.state !== 'done' ? ''
    : books ? `${s.new ? `${s.new} new book${s.new === 1 ? '' : 's'}` : 'No new books'}, checked ${time}` : `Kindle collections updated ${time}`;
  return { text, busy: going && books, bad: s.state === 'failed', again: going || s.returning ? 5000 : 0 };
}

// ask(body or undefined) -> status; show(line); arrived(status) after a search that ended while the page was open;
// returned(back) once a book asked for here was given back, or not; fill(status) when the shelves were made again while
// the library is read, false when somebody is busy on the page and it has to be tried again. drawn: when the page's data was made; syncing: whether a sync went on then.
function createKindle({ ask, show, arrived, returned = () => {}, fill = async () => true, drawn = 0, syncing = false, later = setTimeout, stop = clearTimeout }) {
  let timer = null, searching = false, returning = false, watched = syncing, turn = 0;
  async function look(body) {
    const mine = ++turn; stop(timer);
    let s;
    try { s = await ask(body); } catch (e) {
      if (mine !== turn) return;
      if (body && body.return) { returning = false; returned({ ok: false, text: e.message }); }
      else if (body) show({ text: e.message, busy: false, bad: true, ...(body.want === 'library' && { retry: true }) });
      else if (searching || returning || syncing) timer = later(look, 5000);   // the connection may only be away for a moment
      if (!body && syncing) show({ text: e.message.replace('Try again.', 'Trying again by itself.'), busy: true, bad: true });
      return;
    }
    if (mine !== turn) return;
    const { state, drawn: made = 0 } = s.sync || {};
    syncing = state === 'running'; watched ||= syncing;
    const line = kindleLine(s, watched);
    let owed = false;
    if (made > drawn) { if (await fill(s)) drawn = made; else owed = true; if (mine !== turn) return; }
    show(owed && !line.busy && !line.bad ? { ...line, text: 'There is more to show. It appears when you are done here.' } : line);
    if (line.again || syncing || owed) timer = later(look, line.again || 5000);
    if (searching && !syncing && !line.busy && s.what === 'books' && s.state === 'done') arrived(s);
    searching = line.busy && !syncing;
    if (returning && !s.returning) { returning = false; returned(s.back || { ok: false, text: s.text }); }
  }
  return { look: () => look(), giveBack: (asin, sure) => { returning = true; return look({ return: asin, sure }); }, getBooks: () => { show({ text: 'Getting new books.', busy: true, bad: false }); return look({ want: 'books' }); },
    readAgain: () => look({ want: 'library' }) };
}
if (typeof module !== 'undefined') module.exports = { kindleLine, createKindle };
