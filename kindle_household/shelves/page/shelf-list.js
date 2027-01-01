  // Drawing the list and the menu.
  // The same control again after the rows were replaced; where its row is gone, the row now in that place.
  function rememberFocus() {
    const el = document.activeElement, row = el && el.closest('#list .row');
    if (!row) return () => {};
    const names = [...el.attributes].filter(a => a.name === 'href' || a.name.startsWith('data-')).map(a => `[${a.name}="${CSS.escape(a.value)}"]`).join('');
    const same = el.id ? '#' + CSS.escape(el.id) : `.row[data-key="${CSS.escape(row.dataset.key)}"] ${el.localName}${names}`, at = $$('#list .row').indexOf(row);
    return () => {
      const rows = $$('#list .row'), next = $(same) || $('.open, .rec-do a, .rec-do button', rows[Math.min(at, rows.length - 1)] || $('#list'));
      if (next) next.focus({ preventScroll: true });
    };
  }
  // Drawing replaces every row. While a button is held down that would swallow the click, while a field is
  // being left it would lose the focus, and while one is being typed in, the text. Then it waits.
  let held = false, saving = false, owed = false;
  const typing = () => { const el = document.activeElement; return !!el && el.matches(':is(#list, #about) form:not(.place) input') && el.value !== el.defaultValue; };
  function render() {
    if (held || saving || typing()) { owed = true; return; }
    if ($('#sorter').open) { sorter.refresh(); return; }   // the list is drawn when the cards close
    owed = false;
    const back = rememberFocus(), typed = $$('#list form.place input').filter(i => i.value !== i.defaultValue).map(i => [i.id, i.value]);
    const every = allItems(), order = sorters[sort] || sorters.recent, items = every.filter(x => matches(x.s, x.v)).sort((a, b) => a.v.notMine - b.v.notMine || order(a, b));   // a search finds this reader's own first
    const list = $('#list');
    const recs = ['recs', 'norecs'].includes(filter) ? recRows(filter === 'norecs') : [], lent = filter === 'borrow' ? loans({ q, genre }) : null, lentN = (lent || []).reduce((n, g) => n + g.rows.length, 0);
    if (filter === 'stats') list.innerHTML = noBooks() ? `<div class="empty">${nothing()}</div>` : statsHtml(statsOf(every, { me: ME, genreOf, isRead }), { titles: DATA.total, esc, all: longTables });
    else if (lentN) list.innerHTML = lent.map(g => `<h2 class="group">${esc(g.label)} <span>${g.rows.length}</span></h2>` + g.rows.map(loanRow).join('')).join('');
    else if (!items.length && !recs.length) list.innerHTML = `<div class="empty">${emptyList(every)}</div>`;
    else {
      const rows = items.map(({ s, v }) => ({ au: s.au, genre: genreOf(s), kind: v.kind, html: `<section class="row" data-key="${esc(s.k)}"${openKey === s.k ? ' open' : ''}>${tick(s.k, s.t)}${rowHead(s, v)}${LOOKING ? home && !v.apart ? `<div class="file-as">${takeButton(s)}</div>` : '' : v.toSort ? synopsis(s.k, s.sy || (s.book || {}).sy) + fileAs(v) : ''}${openKey === s.k ? rowBody(s, v) : ''}</section>` }));
      list.innerHTML = groupRows([...rows, ...recs], recs.length ? '' : group).map(g => (g.label ? `<h2 class="group">${esc(g.label)} <span>${g.rows.length}</span></h2>` : '') + g.rows.map(r => r.html).join('')).join('');
    }
    typed.forEach(([id, value]) => { const i = document.getElementById(id); if (i) i.value = value; });
    back();
    renderMenu(every, lent ? lentN : ['recs', 'norecs'].includes(filter) ? recs.length : items.length);
    trimMore();
    renderGenreSelect();
    $('#all-series').innerHTML = [...new Set(SERIES.map(s => s.t))].sort(byTitle).map(t => `<option value="${esc(t)}"></option>`).join('');
    renderBulk();
  }

  // A view that is empty by itself says why; one that a search or genre emptied says that.
  function emptyList(every) {
    if (!narrowed() && nothing()) return nothing();
    if (narrowed()) return `Nothing here matches.${q.trim() && filter !== 'all' ? '<br><button class="btn" type="button" data-filter="all">Search everything</button>' : ''}`;
    if (filter === 'recs' && recsOf(true).length) return 'You dismissed every suggestion. They are under Dismissed.';
    if (['undecided', 'ignored'].includes(filter) && THEM && !elsewhere) return restFailed ? `${esc(OTHER)}’s books could not be loaded.<br><button class="btn" type="button" id="rest-again">Try again</button>` : 'Loading…';
    const to = !LOOKING && toStart(every);
    if (filter === 'all' && to) return `Nothing is on your shelf yet. Take what is yours under “${viewName(GROUPS, to)}”.<br><button class="btn" type="button" data-filter="${to}">Show them</button>`;
    return narrow && filter === 'unfiled' ? 'Nothing left here.' : esc(emptyText(filter, OTHER, DATA.hardcover));
  }
  const noBooks = () => !DATA.total;   // of the whole library: all books can be the other reader's
  const nothing = () => noBooks() ? nothingYet(DATA.sync) : '';
  const numbersOff = () => uncounted(DATA.sync, noBooks() ? 0 : 1);
  // With nothing of their own Reading is empty, so a new shelf opens where there is something to take.
  const toStart = every => every.some(x => !x.v.apart) ? '' : ['unfiled', 'undecided'].find(id => every.some(x => x.v.apart === id)) || '';
  function startFilter() {
    if (chosen || LOOKING || filter !== 'all' || q || genre) return;
    filter = toStart(allItems()) || filter;
  }
  // Suggestions have no genre, and Stats has nothing to narrow.
  const narrowed = () => filter !== 'stats' && !!(q.trim() || (genre || gotOn()) && !['recs', 'norecs'].includes(filter));
  // Borrowed now is Kindle Unlimited by itself, and suggestions are not anybody's yet.
  const gotOn = () => got && !['recs', 'norecs', 'borrow', 'stats'].includes(filter);
  const GOT = { own: 'owned', ku: 'Kindle Unlimited', audio: 'audiobook', print: 'print' };
  // shown: how many rows the list has now.
  function renderMenu(every, shown) {
    const unfiled = every.filter(x => x.v.unfiled), had = unfiled.filter(({ s }) => s.book ? s.book.sd || s.book.sh : s.had).length, gone = recsOf(true).length;
    const counts = { ...menuCounts(GROUPS, { items: every, matches, loans: loans({ q: '', genre: '' }).reduce((n, g) => n + g.rows.length, 0), recs: recsOf(false).length }), norecs: gone };
    const text = (n, v) => { const el = $(n); if (el.textContent !== String(v)) el.textContent = v; }, off = unknownViews(GROUPS, numbersOff()), unknown = THEM && !elsewhere && !LOOKING ? [...new Set([...off, 'undecided', 'ignored'])] : off;
    for (const [id, n] of Object.entries(counts)) if (!unknown.includes(id)) { text('#n-' + id, n.toLocaleString()); $('#n-' + id).classList.toggle('none', !n); }
    unknown.forEach(id => { $('#n-' + id).classList.add('none'); $('#n-' + id).innerHTML = '<span aria-label="not counted yet" role="img">—</span>'; });
    const rows = !['recs', 'norecs', 'borrow', 'stats'].includes(filter), all = narrow && filter === 'unfiled' ? (narrow === 'yes' ? had : unfiled.length - had) : counts[filter];
    text('#view', q.trim() && filter === 'all' ? 'Search results' : viewName(GROUPS, filter));
    text('#count', filter === 'stats' || nothing() || unknown.includes(filter) ? '' : q.trim() && filter === 'all' ? `${shown.toLocaleString()} found${elsewhere ? ' in the whole library' : ''}` : narrowed() ? `${shown.toLocaleString()} of ${all.toLocaleString()} match` : all.toLocaleString());
    $('#q-clear').hidden = !q;
    $('#clear').hidden = !narrowed(); const clears = [q.trim() && 'search', genre && !['recs', 'norecs'].includes(filter) && (q.trim() || gotOn() ? 'genre' : `genre: ${genre}`), gotOn() && (q.trim() || genre ? 'got by' : `got by: ${GOT[got]}`)].filter(Boolean);
    text('#clear', clears.length ? `Clear ${clears.slice(0, -1).join(', ')}${clears.length > 1 ? ' and ' : ''}${clears[clears.length - 1]}` : '');
    $('#everywhere').hidden = !q.trim() || filter === 'all';
    text('#fold', ['Genre, sort', genre, gotOn() && GOT[got]].filter(Boolean).join(' · '));
    $('#got').hidden = $('label[for=got]').hidden = !['recs', 'norecs', 'borrow', 'stats'].every(f => f !== filter);
    $('.toolbar .right').hidden = !rows && filter !== 'borrow'; $('.sorts').hidden = !rows; $('#fold').hidden = $('.toolbar .right').hidden;
    $('#select').hidden = LOOKING || !rows && !selecting; $('.find').hidden = filter === 'stats';
    if (SECOND) { $('#n-narrow-no').textContent = unfiled.length - had; $('#n-narrow-yes').textContent = had; }   // without a second reader the page has no such chips
    $('#narrow').hidden = !['unfiled', 'undecided'].includes(filter); $$('#narrow .chip').forEach(c => { c.hidden = filter !== 'unfiled'; }); $('#sorter-open').disabled = !$('#list .row:not(.rec)');
    $('#narrow-recs').hidden = filter !== 'norecs' && !(filter === 'recs' && gone);
    $$('#narrow .chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.narrow === narrow)));
    $$('#narrow-recs .chip').forEach(c => c.setAttribute('aria-pressed', String(c.dataset.filter === filter)));
    $$('#views .view').forEach(b => { if (b.dataset.filter === (filter === 'norecs' ? 'recs' : filter)) b.setAttribute('aria-current', 'true'); else b.removeAttribute('aria-current'); });
    $('#stat-series').textContent = (every.filter(x => !x.s.book && !x.v.apart).length || every.filter(x => !x.s.book).length).toLocaleString();   // all of them until some are filed
    $('.shell').classList.toggle('bare', !!nothing());
    if (!nothing() && !unknown.length) keepMenu(localStorage, ME, { n: Object.fromEntries($$('#views .n').map(n => [n.id.slice(2), n.textContent])), series: $('#stat-series').textContent, titles: DATA.total.toLocaleString(), date: fmtDate(DATA.exported) });
  }

  // ---------- the menu on a narrow screen: over the page, which waits underneath ----------
  // Not a <dialog>: the list may go on filling in behind it.
  for (const [name, part] of [['--bar', '.topbar'], ['--dock', '.dock']]) new ResizeObserver(() => document.documentElement.style.setProperty(name, $(part).offsetHeight + 'px')).observe($(part));   // they grow when their text wraps
  const longTables = new Set();   // in Stats
  const sideMenu = menuDrawer(() => $('.shell').classList.contains('bare') ? $('#to-settings') : $('#views [aria-current]'));
  function showView(id) {
    chosen = true; filter = id; sideMenu.close($('#view')); render(); scrollTo({ top: 0, behavior: 'instant' });
  }
