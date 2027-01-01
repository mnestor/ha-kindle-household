  // The parts named shelf-* are one function, in this order, and share what is declared in them. What can do without
  // that is in page-*.js, with tests of its own; tests/page-whole.test.js runs them all together.
  // What the page knows, who is looking, and what of it is shown: marks, filters, sorting.
  const DATA = JSON.parse(document.getElementById('data').textContent);
  const SERIES = DATA.series;
  const READERS = DATA.readers;   // [{id, name, app}]; the library comes from the first one's Amazon account
  const ME = DATA.owner;          // whose shelf this is, whoever looks at it
  const [FIRST, SECOND] = READERS, mate = READERS.find(r => r.id !== ME);
  const THEM = mate && mate.id, OTHER = mate && mate.name;
  const VIEWER = DATA.viewer, LOOKING = VIEWER !== ME;   // at somebody else's shelf: theirs to change, but what is on it can be taken for one's own
  const OWNER = READERS.find(r => r.id === ME).name;
  const $ = (s, el) => (el || document).querySelector(s);
  const $$ = (s, el) => Array.from((el || document).querySelectorAll(s));

  // ---------- state ----------
  let filter = 'all';
  let sort = 'recent', group = '';
  let q = '';
  let genre = '';
  let got = '';   // '', 'own' or 'ku': how the books were got
  const GROUPS = menuGroups({ me: ME, second: SECOND, other: OTHER, looking: LOOKING });
  let openKey = null;
  let chosen = false;   // a filter was pressed on this visit

  // Relative addresses: Home Assistant serves this page under a path that changes, and a proxy may have it under one too.
  const jsonBody = body => body && { method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) };
  const ask = createAsk({ renew: DATA.proxied ? null : () => newSession(window) });
  async function get(path) { const r = await ask('api/' + path, { cache: 'no-store' }); if (!r.ok) throw new Error(path + ': ' + r.status); return r.json(); }
  // store.overrides: key -> {on, status, hidden, ignored, by:<reader> for each, genre, note, stars, rd:[book numbers read], rda:[asins read]}
  const marksOn = shelf => createMarks({ shelf, storage: localStorage, send: async body => {
    const r = await ask('api/state/' + shelf, { ...jsonBody(shelf === VIEWER && body) });
    if (!r.ok || !/json/.test(r.headers.get('content-type') || '')) throw new Error('marks: ' + r.status);
    return r.json();
  } });
  const store = marksOn(ME), home = LOOKING ? VIEWER && marksOn(VIEWER) : store;   // home: where changes go
  try { const p = localStorage.getItem('series-shelf-prefs'); if (p) { const o = JSON.parse(p); sort = o.sort || sort; group = o.group || group; } } catch (e) {}

  // ---------- helpers ----------
  const ordinal = n => { const s = ['th','st','nd','rd'], v = n % 100; return n + (s[(v-20)%10] || s[v] || s[0]); };
  const STL = { A: 'Borrowed now', R: 'Read on KU', P: 'Bought', O: 'In library' };
  // nodl=1 is Amazon's own opt-out: their apple-app-site-association excludes any URL carrying it,
  // so iOS leaves the link in the browser instead of handing it to the Amazon app (which, mid-Apple
  // dispute, just bounces back to the browser anyway).
  const amzDp = a => `https://www.amazon.com/dp/${esc(a)}?nodl=1`;
  const amzSearch = t => `https://www.amazon.com/s?i=digital-text&nodl=1&k=${encodeURIComponent(t)}`;

  // Books Amazon has taken down: to Hardcover where it has them, else a search, which finds a new listing.
  const DEAD = DATA.dead || {};
  const bookUrl = (a, title, au) => !Object.hasOwn(DEAD, a) ? amzDp(a) : DEAD[a] ? `https://hardcover.app/books/${encodeURIComponent(DEAD[a])}`
    : amzSearch((title.split(/[:(]/)[0].trim() || title) + ' ' + (au || '').split(';')[0]);
  const LOOKUPS = [['Hardcover', 'https://hardcover.app/search?q='], ['Goodreads', 'https://www.goodreads.com/search?q='], ['Google', 'https://www.google.com/search?q=']];
  const lookups = (title, au, what = 'book') => {
    const words = encodeURIComponent((title.split(/[:(]/)[0].trim() || title) + ' ' + (au || '').split(/[;,]/)[0] + (what === 'series' ? ' series' : ''));
    return `<span class="lookups">Look up: ${LOOKUPS.map(([name, url]) => `<a href="${url}${name === 'Hardcover' ? encodeURIComponent(title.split(/[:(]/)[0].trim() || title) : words}" target="_blank" rel="noopener">${name}</a>`).join(' ')}</span>`;
  };
  const goneTag = a => Object.hasOwn(DEAD, a) && !a.startsWith('hc-') ? `<span class="tag miss">no longer on Amazon${DEAD[a] ? ', opens Hardcover' : ', opens a search'}</span>` : '';

  // '', a reader's id, or 'both'.
  const ownerOf = (k, x) => { const who = readersOf(store.overrides, k, x); return who.length > 1 ? 'both' : who[0] || ''; };
  const readers = (k, action) => { const { s } = itemOf(k); return shelfChange(home.overrides, k, s.book || s, action, VIEWER); };
  const mineAlready = s => readersOf(home.overrides, s.k, s.book || s).includes(VIEWER);
  const WHO = { me: ME, other: OTHER };
  function ov(s) { return store.overrides[s.k] || {}; }
  const SA_KEY = '__standalone';
  function marksOf(k) { const o = store.overrides[k] || {}; return Array.isArray(o.rd) ? o.rd : []; }
  function asinMarks(k) { const o = store.overrides[k] || {}; return Array.isArray(o.rda) ? o.rda : []; }
  function toggleMark(k, num) {
    const s = seriesOf(k), fields = tickNumber(ov(s), num, s.rt == null ? null : Number(s.rt)), was = view(s);
    const read = !(was.marks.has(num) || (was.readThrough != null && num <= was.readThrough));
    changeMarks({ [k]: fields }, `${s.t}, book ${num}: ${read ? 'read' : 'not read'}.`);
  }
  const rangeRead = (b, v) => v.asins.has(b.a) || Array.from({ length: b.r[1] - b.r[0] + 1 }, (_, i) => b.r[0] + i).every(i => v.marks.has(i) || v.readThrough != null && i <= v.readThrough);
  function toggleAsin(k, asin) {
    const book = singles().find(b => b.a === asin) || seriesOf(k).books.find(b => b.a === asin);
    const set = new Set(asinMarks(k)), all = [asin, ...(book.also || [])], was = all.some(a => set.has(a));   // one tick for every edition
    if (was) all.forEach(a => set.delete(a)); else set.add(asin);
    if (book.r && k !== SA_KEY) {
      const s = seriesOf(k), v = view(s), read = rangeRead(book, v);
      changeMarks({ [k]: tickRange(ov(s), asin, book.r, s.rt == null ? null : Number(s.rt), read) }, `${book.t}: ${read ? 'not read' : 'read'}.`);
      return;
    }
    changeMarks({ [k]: { rda: set.size ? [...set] : null } }, `${book.t}: ${was ? 'not read' : 'read'}.`);
  }
  function genreOf(s) { const o = ov(s); return (o.genre != null && o.genre !== '') ? o.genre : (s.g || ''); }
  function allGenres() {
    const c = genre ? { [genre]: 0 } : {};   // the chosen one stays, or the list would be narrowed by something nobody sees
    allItems().filter(({ v }) => ['undecided', 'ignored'].includes(filter) ? v.apart === filter : !v.notMine).forEach(({ s }) => { const g = genreOf(s); if (g) c[g] = (c[g] || 0) + 1; });
    return Object.entries(c).sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0])); }
  function renderGenreSelect() {
    const sel = $('#genre'); const cur = genre;
    sel.innerHTML = '<option value="">All genres</option>' + allGenres().map(([g, n]) => `<option value="${esc(g)}">${esc(g)} (${n})</option>`).join('');
    sel.value = cur;
    let dl = $('#genres'); if (!dl) { dl = document.createElement('datalist'); dl.id = 'genres'; document.body.appendChild(dl); }
    dl.innerHTML = allGenres().map(([g]) => `<option value="${esc(g)}"></option>`).join('');
  }

  const view = s => seriesView(s, { mark: ov(s), own: ownerOf(s.k, s), me: ME, other: OTHER, shortDate, fmtDate });

  // Single books are filed by their ASIN. For sorting and grouping one is a series of one, with the book in .book.
  const placeOf = a => (store.overrides[a] || {}).in;   // put into a series; the next pages show it there
  function bookItem(b) {
    const read = new Set(asinMarks(SA_KEY));
    return { s: { k: b.a, t: b.t, au: b.au, last: b.d || '', have: 1, books: [b], pos: {}, cv: b.cv, g: b.g, cats: b.cats, book: b },
      v: bookView(b, { mark: store.overrides[b.a] || {}, own: ownerOf(b.a, b), read: !!b.read || [b.a, ...(b.also || [])].some(a => read.has(a)), me: ME, other: OTHER }) };
  }
  // Loans of books only the other one reads come apart: they count for the account's limit, and are on this shelf once claimed.
  const lent = () => DATA.lent || { series: [], standalone: [] };
  // The rest of what only the other one reads, fetched once the page is there. Something claimed a moment ago can be in both.
  let elsewhere = null, asking = 0, restFailed = false;
  const rest = () => { const d = elsewhere || { series: [], standalone: [] }, had = new Set([...SERIES.map(s => s.k), ...DATA.standalone.map(b => b.a)]); return { series: d.series.filter(s => !had.has(s.k)), standalone: d.standalone.filter(b => !had.has(b.a)) }; };
  const singles = () => [...DATA.standalone, ...lent().standalone, ...rest().standalone], seriesOf = k => [...SERIES, ...lent().series, ...rest().series].find(s => s.k === k);
  const rowsIn = d => [...d.series.map(s => ({ s, v: view(s) })), ...d.standalone.filter(b => !placeOf(b.a)).map(bookItem)];
  const allItems = () => [...rowsIn(DATA), ...rowsIn(lent()), ...rowsIn(rest())];
  async function loadRest() {
    if (!THEM) return;
    const mine = ++asking; restFailed = false;
    let got = null;
    try { got = await get('elsewhere/' + ME); } catch (e) { /* the view says it */ }
    if (mine !== asking) return;
    if (got) elsewhere = got; else restFailed = true;
    startFilter(); render();
  }
  const itemOf = k => { const s = seriesOf(k); return s ? { s, v: view(s) } : bookItem(singles().find(b => b.a === k)); };

  // ---------- filters / sort ----------
  let narrow = '';   // inside what is nobody's: 'no' or 'yes', has the second reader had it
  const matches = (s, v, asked = { filter, q, genre, narrow, got }) => s.book ? bookMatches(s.book, v, { ...asked, bookGenre: genreOf(s) })
    : seriesMatches(s, v, { ...asked, itsGenre: genreOf(s) });
  const sorters = {
    recent: (a, b) => b.s.last.localeCompare(a.s.last) || byTitle(a.s.t, b.s.t),
    backlog: (a, b) => (backlog(b) - backlog(a)) || b.s.last.localeCompare(a.s.last),
    deep: (a, b) => ((b.v.readThrough ?? b.s.hi ?? 0) - (a.v.readThrough ?? a.s.hi ?? 0)) || b.s.last.localeCompare(a.s.last),
    size: (a, b) => (b.s.have - a.s.have) || b.s.last.localeCompare(a.s.last),
    rated: (a, b) => (b.v.stars - a.v.stars) || b.s.last.localeCompare(a.s.last),
    title: (a, b) => byTitle(a.s.t, b.s.t),
    author: (a, b) => (a.s.au || 'zz').localeCompare(b.s.au || 'zz') || byTitle(a.s.t, b.s.t),
    release: (a, b) => dateKey(a.v.coming && a.v.coming.date).localeCompare(dateKey(b.v.coming && b.v.coming.date)) || b.s.last.localeCompare(a.s.last),
  };
  function s_g(k) { const s = seriesOf(k); return s ? (s.g || '') : ''; }
  function backlog(x) { const n = x.s.n || 0; const at = x.v.readThrough ?? x.s.hi ?? 0; const preAhead = Object.keys(x.v.pre || {}).filter(k => +k > at).length; return Math.max(0, n - at - preAhead); }
