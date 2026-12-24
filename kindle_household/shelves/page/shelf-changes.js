  // Changing one or many, with Undo.
  // A book somebody put into this series can be taken out again.
  const placedTag = b => !b.pl || LOOKING ? '' : placeOf(b.a) || !Object.keys(store.overrides).length
    ? `<button class="btn takeout" type="button" data-takeout="${esc(b.a)}" data-title="${esc(b.t)}">Take out of the series</button>` : '<span class="tag">taken out</span>';
  // ---------- changing one or many, with Undo ----------
  const undos = createUndo(20);
  let going = null;
  function hideDone() { clearTimeout(going); $('#done-bar').hidden = true; }
  // Not from under the keyboard.
  const doneLeaves = () => { clearTimeout(going); going = setTimeout(() => $('#done-bar:has(:focus-visible)') ? doneLeaves() : hideDone(), 10000); };
  function say(message, again = 'Undo last change') {
    $('#done-text').textContent = message; $('#undo').textContent = again; $('#undo').hidden = !undos.size; $('#done-bar').hidden = false; doneLeaves();
  }
  function changeMarks(changes, message) {
    changes = pausedAt(changes, whereAt, k => stopOf(itemOf(k).s), today());
    undos.push({ changes: home.change(withEditions(changes, singles())), message }); if (sorter.open) sorter.changed(message); persist(); render();
    say(message, 'Undo');
    if (moves(changes)) showMoved();
  }
  // Returns the keys of what changed back.
  function undoLast() {
    const last = undos.pop(); if (!last) return [];
    home.change(last.changes); persist(); render();
    say('Undone: ' + last.message.replace(' ' + REMADE, ''), 'Undo one more');
    if (moves(last.changes)) showMoved();
    return Object.keys(last.changes);
  }
  const SAID = { finished: 'finished', dropped: 'dropped', paused: 'paused' };
  function saveField(el) {
    const k = el.form.dataset.key, { s, v } = itemOf(k);
    if (el.value === el.defaultValue || !el.reportValidity()) return;
    const fields = fieldChange(el.name, el.value, { apart: v.apart, me: ME, genre: s.g || '', fin: s.book ? null : finishedAt(s), stop: stopOf(s), reading: readingNow(s, v), today: today() });
    const stopped = () => fields.stop ? `stopped at ${stopText(fields.stop)}` : 'stopping place removed';
    const said = { stopb: stopped, stopc: stopped, on: () => fields.on === null ? 'finished through: automatic' : `finished through book ${fields.on}`, note: () => fields.note ? 'note saved' : 'note removed',
      genre: () => `genre ${fields.genre || s.g || 'removed'}`, status: () => SAID[fields.status] || 'status cleared' }[el.name]();
    el.defaultValue = el.value;
    saving = true;   // the focus is still moving; see render()
    const moved = 'stop' in fields ? stopBooks(s).map(b => [b.a, { stop: null }]) : [];
    const taken = fields['by:' + ME] ? readers(k, 'mine') : {};
    changeMarks({ ...taken, [k]: { ...taken[k], ...fields }, ...Object.fromEntries(moved) }, `${s.t}: ${said}${fields['by:' + ME] ? ', and yours' : ''}.${fields.fin ? ' It comes back when there is a new book.' : ''}`);
    setTimeout(() => { saving = false; if (owed) render(); });
  }
  const hideRow = (s, v) => changeMarks({ [s.k]: { hidden: v.hidden ? null : true } }, `${s.t}: ${v.hidden ? 'shown again' : 'hidden from this shelf'}.`);
  const NOW = { mine: 'yours', ignore: 'ignored', later: 'to sort again' };

  let selecting = false; const picked = new Set();
  const kindOf = k => { const { s, v } = itemOf(k); return [v.apart && 'apart', s.book ? 'book' : !v.apart && 'series'].filter(Boolean).join(' '); };
  const shownKeys = () => $$('#list [data-pick]').map(b => b.dataset.pick);
  const tick = (k, title) => selecting ? `<label class="sel"><input type="checkbox" data-pick="${esc(k)}"${picked.has(k) ? ' checked' : ''} aria-label="Select ${esc(title)}"></label>` : '';
  function renderBulk() {
    $('#list').classList.toggle('selecting', selecting);
    $('#select').setAttribute('aria-pressed', String(selecting));
    $('#bulk').hidden = !selecting; if (!selecting) return;
    const shown = shownKeys(), away = picked.size - shown.filter(k => picked.has(k)).length;
    $('#bulk-count').textContent = picked.size ? `${picked.size} selected${away ? ` (${away} not in this view)` : ''}` : 'Tick what to change';
    $('#bulk-all').textContent = `Select all ${shown.length} shown`; $('#bulk-all').disabled = shown.every(k => picked.has(k));
    $('#bulk-none').disabled = !picked.size;
    const placingAll = $('#bulk-action').value === 'place'; $('#bulk-series').hidden = !placingAll;
    $('#bulk-apply').disabled = !picked.size || !$('#bulk-action').value || (placingAll && !$('#bulk-series').value.trim());
  }
  function setPicked(k, on) {
    if (on) picked.add(k); else picked.delete(k);
    const box = $(`[data-pick="${CSS.escape(k)}"]`); if (box) box.checked = on;
  }
  function applyBulk(keys = [...picked]) {
    const select = $('#bulk-action'), series = $('#bulk-series').value.trim();
    const { changes, skipped } = bulkChanges({ keys, action: select.value, kindOf, readers, finishedAt: k => finishedAt(seriesOf(k)),
      placeIn: k => ({ s: series, n: guessPlace(singles().find(b => b.a === k).t, '', []).n }) });
    const n = keys.filter(k => changes[k]).length, about = Object.hasOwn(NOW, select.value) ? ' already so.' : ` single ${skipped === 1 ? 'book' : 'books'} skipped: only a series can be paused.`;
    if (select.value === 'place') {
      keys.forEach(k => picked.delete(k)); select.value = ''; $('#bulk-series').value = '';
      if (n) changeMarks(changes, `${n} put into ${series}. ${REMADE}` + (skipped ? ` ${skipped} skipped: already a series.` : ''));
      else { say('Only single books can be put into a series.'); render(); }
      return;
    }
    const claimed = Object.keys(changes).filter(k => changes[k]['by:' + ME] && !Object.hasOwn(NOW, select.value)).length;
    const instead = select.value === 'hide' ? keys.filter(k => (changes[k] || {}).ignored).length : 0;
    const text = (n > instead || !instead ? `${n - instead} set to “${select.selectedOptions[0].textContent}”.` : '') + (claimed ? ` ${claimed} now yours.` : '') + (instead ? ` ${instead} not yours, so ignored.` : '') + (skipped ? ` ${skipped}${about}` : '')
      + (keys.length < picked.size ? ` ${picked.size - keys.length} ticked but not in this view: not changed.` : '');
    keys.forEach(k => picked.delete(k)); select.value = '';
    if (n) changeMarks(changes, text); else { say(text); render(); }
  }
