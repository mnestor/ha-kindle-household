  // New data from the server while the page is open, and what Amazon is being asked for.
  const REMADE = 'It shows there in a few seconds.';
  // The server makes the pages again after a book moved; take over their data instead of asking for a reload.
  const freshData = () => get('page/' + ME);
  function takeOver(doc) { SERIES.splice(0, SERIES.length, ...doc.series); DATA.standalone = doc.standalone; DATA.lent = doc.lent; DATA.recs = doc.recs || []; Object.assign(DATA, { total: doc.total || 0, exported: doc.exported || '' }); Object.assign(DEAD, doc.dead); stats(); loadRest(); }
  let waiting = 0;
  async function showMoved() {
    const mine = ++waiting;
    for (let i = 0; i < 30; i++) {
      await new Promise(r => setTimeout(r, 2500));
      if (mine !== waiting) return;
      let doc;
      try { doc = await freshData(); } catch (e) { continue; }
      if (mine !== waiting) return;
      if (!settled(doc, store.overrides)) continue;
      takeOver(doc); render(); return;
    }
    say('The pages have not been made again yet. Your change is saved; reload later to see it.');
  }
  let again = false;   // the button reads the library once more, after a first time that failed
  const giving = createReturn({ readers: READERS, box: $('#give-back'), giveBack: (a, sure) => kindle.giveBack(a, sure), esc });
  // Printed books. One that went in is on the shelf once the app has made the pages again, a few seconds later.
  const printedSays = async r => { const doc = await r.json().catch(() => ({})); if (!r.ok) throw new Error(doc.error || 'The app could not be reached. Try again.'); return doc; };
  let printedWait = 0;
  const printed = createPrinted({ box: $('#printed'), esc,
    get: async () => printedSays(await ask('api/physical', { cache: 'no-store' })),
    post: async body => printedSays(await ask('api/physical', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })),
    changed: async (id, there) => {   // there: whether the book is to be on the shelf now, or off it
      const mine = ++printedWait, a = 'hc-' + id;
      for (let i = 0; i < 30 && mine === printedWait; i++) {
        await new Promise(r => setTimeout(r, 3000));
        let doc; try { doc = await freshData(); } catch (e) { continue; }
        if ([...doc.series.flatMap(s => s.books), ...doc.standalone].some(b => b.a === a) !== there || mine !== printedWait) continue;
        takeOver(doc); startFilter(); renderInPlace();
        say(there ? 'The printed book is on the shelf.' : 'The printed book is off the shelf.');
        return;
      }
    } });
  // New data waits while somebody types, chooses, has a sheet open or scrolls: it would change what is under their hand.
  let scrolled = 0;
  const busyHere = () => held || saving || typing() || Date.now() - scrolled < 1000 || !!$('dialog[open]') || !!document.activeElement.closest('#list select, #list form.place, #bulk')
    || $$('#list form.place input').some(i => i.value !== i.defaultValue);
  // Draws, and puts the row somebody looks at back where it was. At the top of the page there is nothing to keep.
  function renderInPlace() {
    const top = scrollY < 40 && !openKey ? null : anchors($$('#list .row').map(el => ({ key: el.dataset.key, ...(({ top, bottom }) => ({ top, bottom }))(el.getBoundingClientRect()) })),
      { open: openKey, focused: (document.activeElement.closest('#list .row') || { dataset: {} }).dataset.key, from: 0, to: innerHeight });
    render();
    for (const was of top || []) {
      const el = $(`#list .row[data-key="${CSS.escape(was.key)}"]`);
      if (el) { scrollBy({ top: el.getBoundingClientRect().top - was.top, behavior: 'instant' }); return; }
    }
  }
  const kindle = createKindle({
    drawn: DATA.sync.drawn, syncing: DATA.sync.state === 'running',
    fill: async () => {
      if (busyHere()) return false;
      let doc;
      try { doc = await freshData(); } catch (e) { return false; }
      if (busyHere() || !settled(doc, store.overrides)) return false;
      takeOver(doc); startFilter(); renderInPlace(); return true;
    },
    ask: async body => {
      let r;
      try { r = await ask('api/kindle', { ...jsonBody(body) }); } catch (e) { /* no connection */ }
      if (r && r.status === 409) throw new Error('Another book is being returned. Try again in a minute.');
      if (r && r.status === 429) throw new Error('Just checked. Try again in two minutes.');
      if (!r || !r.ok || !/json/.test(r.headers.get('content-type') || '')) throw new Error(DATA.proxied ? ask.lost ? 'Your login has ended. Reload the page.' : 'The app could not be reached. Try again.' : 'Home Assistant could not be reached. Try again.');
      const s = await r.json(); if (s.sync) { const says = () => nothing() + numbersOff(), was = says(); DATA.sync = s.sync; places(); if (was !== says()) renderInPlace(); }
      return s;
    },
    show: line => { $('#kindle-text').textContent = line.text; $('#kindle-text').classList.toggle('bad', line.bad); $('#kindle-count').textContent = line.count || ''; $('#new-books').disabled = line.busy; again = !!line.retry; $('#new-books').textContent = again ? 'Try again' : 'Get new books'; },
    returned: async back => {
      if (back.ok) try { takeOver(await freshData()); render(); } catch (e) { /* the next load shows it */ }
      if (!giving.told(back)) say(back.text);
    },
    arrived: async s => {
      let doc;
      try { doc = await freshData(); } catch (e) { say('The new books are in. Reload the page to see them.'); return; }
      const had = new Set([...SERIES.flatMap(x => x.books), ...DATA.standalone].map(b => b.a));
      takeOver(doc);
      const toFile = [...doc.series, ...doc.standalone].filter(x => !LOOKING && !ownerOf(x.k || x.a, x) && (x.books || [x]).some(b => !had.has(b.a))).length;
      if (toFile && !selecting && !openKey && !sorter.open) { filter = 'unfiled'; sort = $('#sort').value = 'recent'; }   // the new ones are on top there
      render();
      if (s.new) say(`${s.new} new book${s.new === 1 ? '' : 's'}${toFile ? `, ${toFile} to sort` : ''}.`);
    },
  });
  const moves = changes => Object.values(changes).some(f => 'in' in f);
