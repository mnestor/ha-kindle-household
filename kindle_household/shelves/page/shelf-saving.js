  // Sending the marks, and what happens without a connection.
  let retry = null, trying = false, noHelp = false;
  const setSync = (on, error) => {
    clearTimeout(retry); $('#sync').hidden = on;
    if (on) noHelp = false;
    else { drawSync($('#sync'), { unsent: !!home && home.unsent, lost: ask.lost, answered: !!error && error.name !== 'TypeError', trying, again: noHelp, proxied: DATA.proxied }); retry = setTimeout(pull, 10000); }   // fetch() without a connection throws a TypeError
  };
  // Without a connection the marks stay in this browser and go out on the next visit.
  async function talk(work) {
    const before = JSON.stringify(store.overrides);
    try { await work(); } catch (e) { setSync(false, e); return false; }
    setSync(true);
    if (JSON.stringify(store.overrides) !== before) render();
    return true;
  }
  const both = async work => { await work(); if (LOOKING) { await store.sync(); render(); } };
  const persist = async () => { if (await talk(() => both(() => home.save()))) kindle.look(); };
  const pull = async () => { const ok = await talk(() => both(() => home && home.sync())); if (ok) kindle.look(); return ok; };
  async function tryAgain() {
    if (trying) return;
    if (ask.lost) { top.location.reload(); return; }
    const unsent = !!home && home.unsent, press = $('#retry');
    trying = noHelp = true; press.textContent = 'Trying…'; press.setAttribute('aria-disabled', 'true');
    let ok;
    try { [ok] = await Promise.all([pull(), new Promise(r => setTimeout(r, 400))]); }   // long enough to be seen
    finally { trying = false; press.setAttribute('aria-disabled', 'false'); press.textContent = ask.lost ? 'Reload' : 'Try again'; }
    if (ok) say(unsent ? 'Saved.' : 'Connected again.');
  }
