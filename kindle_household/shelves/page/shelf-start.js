  // Everything is there: fills in the names and draws for the first time.
  $$('[data-for]').forEach(el => { if (!SECOND || el.dataset.for === 'second' && ME !== SECOND.id) el.remove(); });
  $$('[data-name]').forEach(el => { el.textContent = { first: FIRST.name, second: SECOND && SECOND.name, other: OTHER }[el.dataset.name]; });
  function places() {
    const html = placesHtml(READERS, { shelf: ME, viewer: DATA.viewer }, esc);
    if ($('#places').dataset.html !== html) $('#places').innerHTML = $('#places').dataset.html = html;   // keeps the focus on it
    const failed = DATA.sync.state === 'failed' && DATA.sync.why === 'signin', ids = failed && !DATA.lost.includes(READERS[0].id) ? [READERS[0].id, ...DATA.lost] : DATA.lost, lost = ids.length > 0;
    $('#to-settings').classList.toggle('bad', lost); $('#to-settings').textContent = lost ? 'Settings: Amazon sign-in lost' : 'Settings';
    $('#menu-mark').hidden = !lost; $('#lost-text').textContent = lostText(ids, READERS);
    $('#lost').hidden = !lost || failed && (DATA.sync.first || $('#kindle-text').classList.contains('bad'));   // the line of the sync says it already
  }
  places(); $('#views').innerHTML = menuHtml(GROUPS, esc);
  if (DATA.viewer !== ME) $('#to-settings').href = 'settings?shelf=' + encodeURIComponent(ME);   // its menu stays with this shelf
  if (DATA.viewer && DATA.viewer !== ME) { $('.shell').classList.add('theirs'); $('#whose').hidden = false; $('#whose').textContent = `${READERS.find(r => r.id === ME).name}’s`; $('#other-shelf').hidden = false; $('#other-shelf').innerHTML = `This is <b>${esc(READERS.find(r => r.id === ME).name)}’s</b> shelf. Only they change it. “Mine too” puts something on yours. <a href="./">Back to my shelf</a>`; }
  if (DATA.shared) $('#how-read').textContent = 'You share one Amazon account, so where somebody is in a book, and what Amazon marks as read, is not used: Amazon does not say whose it is. What you have finished, and where you stopped, is what you enter';
  function stats() { $('#stat-titles').textContent = DATA.total.toLocaleString(); $('#stat-date').textContent = fmtDate(DATA.exported); $('#stats').hidden = !DATA.total; }
  stats();
  $('#new-books').addEventListener('click', () => again ? kindle.readAgain() : kindle.getBooks());
  $('#printed-open').addEventListener('click', () => printed.open());
  $('#printed-open').hidden = LOOKING;   // the household's, added from one's own shelf
  const asked = askedView(location.search, GROUPS), help = new URLSearchParams(location.search).has('help');   // from the menu in Settings
  if (asked) { filter = asked; chosen = true; }
  if (asked || help) history.replaceState(history.state, '', shelfLink({ shelf: ME, viewer: DATA.viewer }));   // loading the page again must not go back to it
  startFilter(); render();
  if (help) showKeys();
  loadRest();
  takeKeys(window);
  pull();
  document.addEventListener('visibilitychange', () => {
    if (document.visibilityState === 'visible') pull();
    else if (typing()) saveField(document.activeElement);   // closing the tab would lose it
  });   // marks made on another device
