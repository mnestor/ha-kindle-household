  // What a click does.
  // Not for a select: its list swallows the mouseup.
  document.addEventListener('mousedown', e => { held = !!e.target.closest('button, a, label, input, .row-head'); }, true);
  document.addEventListener('click', () => { held = false; }, true);
  const release = () => setTimeout(() => { held = false; if (owed) render(); });
  ['mouseup', 'dragend', 'blur'].forEach(name => window.addEventListener(name, release));
  document.addEventListener('focusout', () => setTimeout(() => { if (owed) render(); }));
  // An iPhone that takes its keyboard away while a full-screen view opens can leave the page shifted under the finger:
  // the buttons are drawn in one place and pressed in another. So the keyboard goes first, and the view after it.
  const touch = matchMedia('(pointer: coarse)');
  let opening = false;
  function keyboardAway(then) {
    const el = document.activeElement;
    if (opening) return;
    if (!touch.matches || !el || !el.matches('input:not([type=checkbox]), textarea')) { then(); return; }
    opening = true; el.blur();
    setTimeout(() => { opening = false; if (!$('dialog[open]')) then(); }, 350);
  }
  document.addEventListener('click', e => {
    const mk = e.target.closest('[data-mark]');
    if (mk) { toggleMark(mk.dataset.key, Number(mk.dataset.mark)); return; }
    const view = e.target.closest('[data-filter]');
    if (view) { showView(view.dataset.filter); return; }
    if (e.target.closest('#q-clear')) { q = $('#q').value = ''; render(); $('#q').focus(); return; }
    if (e.target.closest('#clear')) { q = $('#q').value = ''; genre = $('#genre').value = ''; got = $('#got').value = ''; render(); $('#q').focus(); return; }
    const nar = e.target.closest('[data-narrow]');
    if (nar) { narrow = nar.dataset.narrow; render(); return; }
    const more = e.target.closest('.syn-more');
    if (more) {
      const box = more.closest('.syn'), k = box.dataset.syn, open = !longOpen.has(k);
      if (open) longOpen.add(k); else longOpen.delete(k);
      box.classList.toggle('open', open); more.setAttribute('aria-expanded', String(open)); more.textContent = open ? 'Less' : 'More'; return;
    }
    const back = e.target.closest('[data-restore]');
    if (back) { changeMarks({ [back.dataset.restore]: { hidden: null } }, `${back.dataset.title}: suggested again.`); return; }
    const long = e.target.closest('[data-all]');
    if (long) { longTables.add(long.dataset.all); render(); $('#stats-' + long.dataset.all).focus({ preventScroll: true }); return; }
    const no = e.target.closest('[data-dismiss]');
    if (no) { changeMarks({ [no.dataset.dismiss]: { hidden: true } }, `${no.dataset.title}: dismissed. It is under “Dismissed” now.`); return; }
    const out = e.target.closest('[data-takeout]');
    if (out) { changeMarks({ [out.dataset.takeout]: { in: null } }, `${out.dataset.title}: a single book again. ${REMADE}`); return; }
    const star = e.target.closest('[data-stars]');
    if (star) { const { s, v } = itemOf(star.dataset.of), n = Number(star.dataset.stars), to = v.stars === n ? null : n; changeMarks({ [s.k]: { stars: to } }, `${s.t}: ${to ? `${to} of 5 stars` : 'rating removed'}.`); return; }
    const who = e.target.closest('[data-who]');
    if (who) { markOne(who.dataset.of || (who.form || who.closest('[data-key]')).dataset.key, who.dataset.who); return; }
    const take = e.target.closest('[data-take]');
    if (take) { takeIt(take.dataset.take); return; }
    if (e.target.closest('#rest-again')) { loadRest(); render(); return; }
    if (e.target.closest('#done-close')) { hideDone(); $('#view').focus({ preventScroll: true }); return; }
    if (e.target.closest('#undo')) {
      undoLast(); return;
    }
    const give = e.target.closest('[data-give]');
    if (give) { const { s, v } = itemOf(give.dataset.of); giving.open(s.books.find(b => b.a === give.dataset.give), v.own); return; }
    if (e.target.closest('#keys-open')) { sideMenu.close($('#menu-open')); showKeys(); return; }
    if (e.target.closest('#retry')) { tryAgain(); return; }
    if (e.target.closest('#fold')) { $('#fold').setAttribute('aria-expanded', String($('.wrap').classList.toggle('unfolded'))); return; }
    if (e.target.closest('#select')) { selecting = !selecting; picked.clear(); $('#bulk-action').value = ''; render(); return; }
    if (e.target.closest('#bulk-all')) { shownKeys().forEach(k => setPicked(k, true)); renderBulk(); return; }
    if (e.target.closest('#bulk-none')) { [...picked].forEach(k => setPicked(k, false)); renderBulk(); return; }
    if (e.target.closest('#bulk-apply')) { applyBulk(); return; }
    if (e.target.closest('#to-top')) { scrollTo({ top: 0, behavior: matchMedia('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth' }); return; }
    if (e.target.closest('#sorter-open')) { const rows = $$('#list .row').map(r => r.dataset.key); keyboardAway(() => sorter.start(rows)); return; }
    const pill = e.target.closest('[data-status]');
    if (pill && !selecting) { openStatus(pill.dataset.status); return; }
    const head = e.target.closest('.row-head');
    if (head && selecting) { const k = head.closest('.row').dataset.key; setPicked(k, !picked.has(k)); renderBulk(); return; }
    if (head && smallScreen.matches && LOOKING) { const k = head.closest('.row').dataset.key; keyboardAway(() => { $('#about .about-text').innerHTML = aboutHtml(k); $('#about').showModal(); $('#about').scrollTop = 0; }); return; }
    if (head && smallScreen.matches) { const rows = $$('#list .row').map(r => r.dataset.key), at = rows.indexOf(head.closest('.row').dataset.key); openKey = null; keyboardAway(() => sorter.start(rows, at)); return; }
    // A click without detail came from the keyboard: then what opened has to be in view.
    if (head) { const k = head.closest('.row').dataset.key; openKey = openKey === k ? null : k; render(); if (openKey) { $('#list .row-body').classList.add('opening'); const el = $(`.row[data-key="${CSS.escape(openKey)}"]`); if (el) { goTo(el); if (!e.detail && el.getBoundingClientRect().bottom > innerHeight) $('.row-head', el).scrollIntoView(); } } return; }
    const act = e.target.closest('[data-act="hide"]');
    if (act) { const { s, v } = itemOf(act.form.dataset.key); hideRow(s, v); return; }
  });
  // The row the keys work on is the one with the focus.
  const rowNow = () => document.activeElement && document.activeElement.closest('#list .row');
  const goTo = row => { $('.open, .rec-do a, .rec-do button', row).focus({ preventScroll: true }); ($('.row-head', row) || row).scrollIntoView({ block: 'nearest' }); };
  function takeIt(k) {
    const { s } = itemOf(k), changes = home && readers(k, 'mine');
    if (changes) changeMarks(changes, `${s.t}: on your shelf too.`); else say(`${s.t}: ${home ? 'on your shelf already' : 'not taken, because you have no shelf yet'}.`);
    if ($('#about').open) $('#about .about-text').innerHTML = aboutHtml(k);
  }
  function markRow(row, action) {
    if (LOOKING) { if (action === 'mine' && row && !row.matches('.rec')) takeIt(row.dataset.key); else say(`This is ${OWNER}’s shelf, so only ${OWNER} can change it. “Mine too” puts something on yours.`); return; }
    if (selecting && picked.size) {
      const keys = tickedInView(picked, shownKeys());
      if (!keys.length) { say('Nothing changed: what you ticked is not in this view.'); return; }
      $('#bulk-action').value = action; applyBulk(keys); return;
    }
    const k = row && row.dataset.key;
    if (!k) return;
    if (row.matches('.rec')) { const does = $(action === 'hide' ? '[data-dismiss]' : `[data-who="${action}"]`, row); if (does) does.click(); return; }
    markOne(k, action);
  }
  // Whether it changed anything.
  function markOne(k, action) {
    const { s, v } = itemOf(k);
    if (action === 'hide' && !v.apart) { hideRow(s, v); return true; }
    const { changes } = bulkChanges({ keys: [k], action, kindOf, readers, finishedAt: () => finishedAt(s) }), fields = changes[k], does = fields && fields.ignored ? 'ignore' : action;
    if (!fields) { say(`${s.t}: ${action === 'paused' ? 'only a series can be paused' : v.ignored ? 'ignored already' : 'as before'}.`); return false; }
    changeMarks(changes, `${s.t}: ${['status' in fields && (SAID[fields.status] || action === 'auto-status' && 'status cleared'), does === 'ignore' && !v.apart && 'taken off your shelf', NOW[does] ? NOW[does] + (does === 'mine' && v.notMine ? ' too' : '') : fields['by:' + ME] && NOW.mine].filter(Boolean).join(', and ')}.`);
    return true;
  }
