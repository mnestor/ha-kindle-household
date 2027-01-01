  // The keyboard, and the fields of a form.
  let keysFrom = null;   // the row to go back to
  function showKeys() { const row = rowNow(); keysFrom = row && row.dataset.key; $('#keys').showModal(); }
  $('#keys').addEventListener('close', () => { const row = keysFrom && $(`#list .row[data-key="${CSS.escape(keysFrom)}"]`); if (row) goTo(row); });
  $('#keys').addEventListener('click', e => { if (e.target === e.currentTarget) e.currentTarget.close(); });   // beside the box
  document.addEventListener('keydown', e => {
    if (sideMenu.key(e)) return;
    if (sorter.open) { sorter.key(e, keyAction(e, { typing: false })); return; }
    if ($('#status').open || $('#give-back').open) return;
    if ($('#keys').open) { if (e.key === '?') { e.preventDefault(); $('#keys').close(); } return; }
    const el = e.target, field = el.closest('#list form.controls:not(.place) input');
    if (el.id === 'q' && (e.key === 'Enter' || e.key === 'ArrowDown') && $('#list .row')) { e.preventDefault(); goTo($('#list .row')); return; }
    if (field && e.key === 'Enter' && el.name === 'stopb') { e.preventDefault(); const next = el.form.elements.stopc; next.focus(); next.select(); return; }
    if (el.closest('#list form') && (e.key === 'Escape' || (field && e.key === 'Enter'))) {
      e.preventDefault();
      if (e.key === 'Escape' && el.defaultValue != null) el.value = el.defaultValue;
      goTo(el.closest('.row')); return;   // leaving the field saves it
    }
    const does = keyAction(e, { typing: el.matches('input:not([type=checkbox]), select, textarea') });
    if (!does) return;
    const row = rowNow();
    if (does.field && (LOOKING || !row || row.matches('.rec'))) return;
    if (does.move && !$('#list .row')) return;   // nothing to go to: the key scrolls as usual
    e.preventDefault();
    if (does.move) {
      const rows = $$('#list .row'), next = row ? rows[rows.indexOf(row) + does.move] : rows.find(r => r.getBoundingClientRect().bottom > 0);
      if (next) goTo(next);
    } else if (does.help) showKeys();
    else if (does.search) { if (filter === 'stats') showView('all'); $('#q').focus(); $('#q').select(); }
    else if (does.undo) {
      const keys = undoLast();
      const again = $$('#list .row').find(r => keys.includes(r.dataset.key)); if (again) goTo(again);
    }
    else if (does.field) {
      const k = row.dataset.key;
      if (openKey !== k) { openKey = k; render(); }
      const input = document.getElementById(`${does.field}-${k}`);
      input.focus(); input.select();
    } else {
      markRow(row, does.mark);
      if (rowNow()) goTo(rowNow());   // the next one, when the marked row left the list
    }
  });
  document.addEventListener('submit', e => {
    const place = e.target.closest('form.place');
    if (place) {
      e.preventDefault();
      const s = place.elements.series.value.trim(), number = placeNumber(place.elements.number.value);
      if (!s) { place.elements.series.focus(); return; }
      if (number === undefined) { place.elements.number.focus(); return; }
      changeMarks({ [place.dataset.asin]: { in: { s, n: number } } }, `${place.dataset.title}: ${placeWords(number)} of ${s}. ${REMADE}`);
      return;
    }
    if (e.target.closest('form.controls')) e.preventDefault();   // Enter in a field: its change is saved already
  });
  document.addEventListener('change', e => {
    if (e.target.dataset.pick) { setPicked(e.target.dataset.pick, e.target.checked); renderBulk(); return; }
    if (e.target.id === 'bulk-action') { renderBulk(); if (e.target.value === 'place') $('#bulk-series').focus(); return; }
    if (e.target.closest(':is(#list, #about) form.controls:not(.place)')) { saveField(e.target); return; }
    const cb = e.target.closest('input[data-rdbook]'); if (!cb) return;
    const k = cb.dataset.key, num = cb.dataset.num;
    if (num) toggleMark(k, Number(num)); else toggleAsin(k, cb.dataset.rdbook);
  });
  // Drawing the row again must not fold it. This event does not bubble.
  document.addEventListener('toggle', e => { const k = e.target.dataset && e.target.dataset.more; if (k) { if (e.target.open) moreOpen.add(k); else moreOpen.delete(k); } }, true);
  window.addEventListener('resize', trimMore);
  window.addEventListener('scroll', () => { scrolled = Date.now(); $('#to-top').hidden = scrollY < innerHeight; }, { passive: true });
  $('#bulk-series').addEventListener('input', renderBulk);
  $('#q').addEventListener('input', e => { q = e.target.value; render(); });
  $('#places').addEventListener('change', e => openShelf(e.target));
  $('#genre').addEventListener('change', e => { genre = e.target.value; render(); });
  $('#got').addEventListener('change', e => { got = e.target.value; render(); });
  const keepPrefs = () => { try { localStorage.setItem('series-shelf-prefs', JSON.stringify({ sort, group })); } catch (er) {} render(); };
  $('#sort').addEventListener('change', e => { sort = e.target.value; keepPrefs(); });
  $('#group').addEventListener('change', e => { group = e.target.value; keepPrefs(); });
  $('#sort').value = sort; $('#group').value = group;
