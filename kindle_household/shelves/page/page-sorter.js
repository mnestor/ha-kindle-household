// The full-screen cards. pages.py puts this file into the page; the rules are in page-sort.js.
// Two uses: filing (every answer brings the next item to sort) and browsing (a change stays on the item, up and
// down go through the list).
// card(k), about(k): html. rating(k): { stars, html of the five to choose from }, or null for what cannot be rated. isBook(k): a single book cannot be paused. mark(k, action): { done, text }.
// states(k): the actions that are already so. exists(k): a book put into a series is gone from the list.
// sides: the action of a swipe to the left and to the right, names: what it is called.
function createSorter({ box, sheet, card, about, rating, isBook, isOpen, exists, states, mark, undo, sides, names, closed }) {
  const $ = s => box.querySelector(s), stage = $('.sorter-stage'), pop = $('.sorter-pop');
  // The stars to choose from come out beside their button, and go with the next press anywhere else.
  const choose = on => { pop.hidden = !on; $('[data-sorter=rate]').setAttribute('aria-expanded', String(on)); };
  const NAMES = { ...names, up: 'Skip', down: 'Previous' };
  const MARKS = ['mine', 'ignore', 'finished', 'dropped', 'paused', 'hide'], STATUS = ['finished', 'dropped', 'paused'];
  const calm = matchMedia('(prefers-reduced-motion: reduce)');
  let queue, browsing = false, from = null, leaving = false, acting = false, text = '';

  // As much of the synopsis as this screen has room for, in whole lines.
  function fit() {
    const text = $('.sort-syn'); if (!text) return;
    text.style.webkitLineClamp = 'none';
    text.style.webkitLineClamp = Math.max(1, Math.floor(text.clientHeight / parseFloat(getComputedStyle(text).lineHeight)));
  }
  window.addEventListener('resize', fit);

  function show(said) {
    while (queue.key && !exists(queue.key)) queue.go(1);
    text = said;
    const k = queue.key, left = queue.skipped.length;
    leaving = false; from = null;
    box.classList.toggle('done', !k);
    $('.sorter-count').textContent = k ? `${queue.place} of ${queue.total}` : '';
    $('[data-sorter=back]').disabled = !queue.canGoBack;
    $('.sorter-said').textContent = said;
    stage.innerHTML = k ? `<article class="sort-card">${card(k)}<b class="sort-side" aria-hidden="true"></b></article>`
      : `<div class="sort-end"><h2>That was the last one</h2>${browsing ? '' : `<p>${left ? `${left} skipped, still to sort.` : 'Nothing skipped.'}</p>`}${left ? '<button class="btn" type="button" data-sorter="again">Go through the skipped</button>' : ''}<button class="btn" type="button" data-sorter="close">Back to the list</button></div>`;
    choose(false);
    if (k) {
      const rate = rating(k), given = rate && rate.stars;
      $('.sorter-rate').hidden = !rate; pop.innerHTML = rate ? rate.html : '';
      $('[data-sorter=rate]').classList.toggle('given', !!given); $('[data-sorter=rate] span').textContent = given ? `${given} of 5` : 'Rate';
      $('[data-sorter=paused]').disabled = isBook(k);
      const on = states(k);
      $('[data-sorter=hide]').hidden = !on.includes('mine');   // what is not theirs is ignored instead
      box.querySelectorAll('[data-sorter]').forEach(b => {
        const does = sides[b.dataset.sorter] || b.dataset.sorter;
        if (MARKS.includes(does)) b.setAttribute('aria-pressed', String(on.includes(does)));
      });
    }
    fit();
    if (!box.contains(document.activeElement)) stage.focus();
  }

  function act(action, side) {
    if (leaving || !queue.key) return;
    const already = states(queue.key).includes(action);
    let said = browsing ? '' : 'Skipped.';
    if (action !== 'skip' && !(browsing && already && !STATUS.includes(action) && action !== 'hide')) {
      acting = true;
      const answer = mark(queue.key, browsing && already && STATUS.includes(action) ? 'auto-status' : action);   // pressed again: off
      acting = false; said = answer.text;
      if (!answer.done) { settle(); $('.sorter-said').textContent = said; return; }
      if (browsing) queue.stay();
    }
    if (browsing && !side) { show(said); return; }
    if (browsing) queue.go(1); else queue.step(action !== 'skip');
    leaving = true;   // a second tap must not land on the next one
    const el = $('.sort-card');
    el.classList.add('leaving');
    el.style.transform = { left: 'translateX(-120%) rotate(-12deg)', right: 'translateX(120%) rotate(12deg)', up: 'translateY(-110%)' }[side] || 'scale(.92)';
    setTimeout(() => show(said), calm.matches ? 0 : 170);
  }
  function previous() { settle(); if (browsing && !leaving) { queue.go(-1); show(''); } }
  const swipe = side => side === 'down' ? previous() : act(side === 'up' ? 'skip' : sides[side], side);
  const settle = () => { const el = $('.sort-card'); if (el) { el.classList.remove('moving'); el.style.transform = ''; el.dataset.side = ''; } };

  function back() {
    if (leaving) return;
    const last = queue.back();
    if (!last) return;
    if (last.changed) undo();
    show(last.changed ? 'Undone.' : 'Back to the one you skipped.');
  }
  function more() { if (leaving || !queue.key) return; sheet.querySelector('.about-text').innerHTML = about(queue.key); sheet.showModal(); sheet.scrollTop = 0; }

  stage.addEventListener('pointerdown', e => {
    choose(false);
    if (leaving || !e.isPrimary || e.button || !e.target.closest('.sort-card') || e.target.closest('a, button')) return;
    from = { x: e.clientX, y: e.clientY, t: e.timeStamp };
    stage.setPointerCapture(e.pointerId);
  });
  const moved = e => ({ dx: e.clientX - from.x, dy: e.clientY - from.y, width: stage.clientWidth });
  stage.addEventListener('pointermove', e => {
    if (!from) return;
    const to = moved(e), el = $('.sort-card'), side = swipeSide({ ...to, ms: Infinity });   // what letting go here would do
    if (side === 'down' && !browsing) { settle(); return; }
    el.classList.add('moving');
    el.style.transform = `translate(${to.dx}px, ${browsing ? to.dy : Math.min(to.dy, 0)}px) rotate(${to.dx / 25}deg)`;
    el.dataset.side = side || ''; if (side) $('.sort-side').textContent = NAMES[side];
  });
  stage.addEventListener('pointerup', e => {
    if (!from) return;
    const side = swipeSide({ ...moved(e), ms: Math.max(1, e.timeStamp - from.t) });
    from = null;
    if (side) { $('.sort-card').classList.remove('moving'); swipe(side); } else settle();
  });
  stage.addEventListener('pointercancel', () => { from = null; settle(); });

  box.addEventListener('click', e => {
    const does = (e.target.closest('[data-sorter]') || { dataset: {} }).dataset.sorter;
    if (does !== 'rate' && !e.target.closest('.sorter-pop')) choose(false);
    if (!does) return;
    if (does === 'rate') choose(pop.hidden);
    else if (does === 'close') leave();
    else if (does === 'back') back();
    else if (does === 'again') { queue = createQueue(queue.skipped, isOpen); show(''); }
    else if (does === 'more') more();
    else if (does === 'up') swipe(does);
    else if (sides[does]) act(sides[does], browsing ? null : does);
    else act(does);
  });

  // The sheet goes away on a press beside it, or when its top is pulled down.
  let pulled = null;
  sheet.addEventListener('click', e => { if (e.target === sheet || e.target.closest('[data-close]')) sheet.close(); });
  const top = sheet.querySelector('.about-top');
  top.addEventListener('pointerdown', e => { if (!e.target.closest('button')) { pulled = e.clientY; top.setPointerCapture(e.pointerId); } });
  top.addEventListener('pointermove', e => { if (pulled != null) sheet.style.transform = `translateY(${Math.max(0, e.clientY - pulled)}px)`; });
  const dropped = e => { if (pulled == null) return; const far = e.type === 'pointerup' && e.clientY - pulled > 70; pulled = null; sheet.style.transform = ''; if (far) sheet.close(); };
  top.addEventListener('pointerup', dropped); top.addEventListener('pointercancel', dropped);

  // On a phone, going back means leaving this view, not the page. The one entry for it stays when the view is closed
  // with a button: taking it out needs history.back(), which comes late and can then leave the page.
  window.addEventListener('popstate', () => { if (box.open) leave(); });
  // Not on the close event: that can come after the next card was opened.
  function leave() { if (sheet.open) sheet.close(); box.close(); closed(); setTimeout(() => { history.scrollRestoration = 'auto'; }, 500); }
  box.addEventListener('cancel', e => { if (e.target === box) { e.preventDefault(); leave(); } });

  return {
    get open() { return box.open; },
    // at: the row pressed, to look through the list from there; without it, filing.
    start(keys, at) {
      browsing = at != null; queue = createQueue(keys, isOpen, 20, at || 0);
      NAMES.up = browsing ? 'Next' : 'Skip'; $('[data-sorter=up] span').textContent = NAMES.up;
      history.scrollRestoration = 'manual';   // or going back scrolls away from the row it returns to
      if (!(history.state || {}).cards) history.pushState({ cards: true }, ''); box.showModal(); stage.focus(); show('');
    },
    get current() { return queue.key; },
    // Something was changed in the sheet, or on another device.
    changed(message) { if (!acting) { queue.stay(); text = message; } },
    refresh() {
      if (acting || leaving || from) return;
      show(text);
      if (!sheet.open) return;
      if (!queue.key) { sheet.close(); return; }
      const at = sheet.scrollTop, focus = document.activeElement.id;
      sheet.querySelector('.about-text').innerHTML = about(queue.key); sheet.scrollTop = at;
      const el = focus && document.getElementById(focus); if (el) el.focus({ preventScroll: true });
    },
    // action: what keyAction() makes of the key
    key(e, action) {
      if (sheet.open) return;
      const side = { ArrowLeft: 'left', ArrowRight: 'right', ArrowUp: 'up', ArrowDown: 'down' }[e.key];
      if (side) { e.preventDefault(); if (!e.repeat) swipe(side); }
      else if (action && action.undo) back();
      else if (action && action.mark) act(action.mark);
    },
  };
}
