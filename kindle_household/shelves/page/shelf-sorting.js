  // The status sheet, and sorting one by one.
  // ---------- status in one press ----------
  function openStatus(k) {
    const { s, v } = itemOf(k), now = v.apart ? '' : ov(s).status || '', choice = (action, text, on) => `<button class="btn" type="button" data-set="${action}" aria-pressed="${on}">${text}</button>`;
    $('#status').dataset.key = k;
    const status = `<h3>${v.apart ? 'Yours, and' : 'Status'}</h3><div class="choices">${v.apart ? '' : choice('auto-status', s.book ? 'None' : 'Automatic', !now)}${choice('finished', 'Finished', now === 'finished')}${s.book ? '' : choice('paused', 'Paused', now === 'paused')}${choice('dropped', 'Dropped', now === 'dropped')}</div>`;
    const who = `<h3>${v.toSort ? 'Is it yours?' : `Whose it is: ${whoseIs(v.own, WHO)}`}</h3><div class="choices">${readerChoices(v).map(([does, text]) => choice(does, text, false)).join('')}</div>`;
    $('#status').innerHTML = `<h2 id="status-title">${esc(s.t)}</h2>${v.apart ? who + status : status + who}
      <div class="sheet-end">${v.apart ? '' : `<button class="btn quiet" type="button" data-set="hide">${v.hidden ? 'Unhide' : 'Hide from shelf'}</button>`}<button class="btn" type="button" data-set="">Cancel</button></div>`;
    $('#status').showModal();
  }
  $('#status').addEventListener('click', e => {
    const set = e.target.closest('[data-set]');
    if (!set && e.target !== e.currentTarget) return;
    e.currentTarget.close();
    if (set && set.dataset.set && set.getAttribute('aria-pressed') !== 'true') markOne(e.currentTarget.dataset.key, set.dataset.set);
  });

  // ---------- sorting one by one ----------
  const facts = (s, v) => [s.book && (s.book.f ? s.book.f.join(' + ') : s.book.bd === 'A' && 'audiobook'), s.last && fmtDate(s.last), genreOf(s)].filter(Boolean).map(esc).join(' · ');
  const howFar = (s, v) => { const p = progress(s, v); return `<div class="how-far"><p><b>${p.count}</b> · ${p.read}</p><i class="bar" aria-hidden="true"><i style="width:${Math.round(p.part * 100)}%"></i></i></div>`; };
  const extras = (s, v) => [s.gaps && s.gaps.length && `Missing ${s.gaps.length === 1 ? 'book' : 'books'} ${s.gaps.slice(0, 6).join(', ')}${s.gaps.length > 6 ? '…' : ''}`,
    v.coming && `Book ${v.coming.num} comes ${fmtDate(v.coming.date) || 'soon'}`, v.note && `Note: ${esc(v.note)}`].filter(Boolean).map(x => `<p class="extra">${x}</p>`).join('');
  const signOf = s => !SECOND ? '' : (s.book ? s.book.sd || s.book.sh : s.had) ? `${esc(SECOND.name)} has had it` : `No sign of ${esc(SECOND.name)}`;
  const smallScreen = matchMedia('(max-width: 560px)');   // no room there to open a row in place
  const exists = k => !!seriesOf(k) || (!placeOf(k) && singles().some(b => b.a === k));
  const words = s => s.sy || (s.book || {}).sy || '';
  const aboutHtml = k => { const { s, v } = itemOf(k); return `<h2>${esc(s.t)}</h2><p>${esc(s.au || '')}</p><p>${facts(s, v)}${v.unfiled && signOf(s) ? ' · ' + signOf(s) : ''}</p>${words(s) ? `<p class="full">${esc(words(s))}</p>` : ''}${v.where ? `<p class="where">${v.where}</p>` : ''}${rowBody(s, v, true)}`; };
  const sorter = createSorter({
    box: $('#sorter'), sheet: $('#about'), sides: { right: 'mine', left: 'ignore' }, names: { right: 'Mine', left: 'Ignore' },
    card: k => { const { s, v } = itemOf(k); return `<div class="sort-head">${coverImg(s, v, 300, 'sort-cover')}<div><h2>${esc(s.t)}</h2><p class="by">${esc((s.au || '').split(';')[0])}</p></div></div>${howFar(s, v)}<p class="facts">${facts(s, v)}${v.unfiled && signOf(s) ? `<br><b>${signOf(s)}</b>` : ''}</p>${v.unfiled ? '' : `<p><span class="pill ${v.pillClass}">${esc(v.pillText)}</span></p>${stopLine(s, v)}`}${extras(s, v)}${words(s) ? `<p class="sort-syn">${esc(words(s))}</p>` : '<p class="facts">No synopsis. “More” has places to look it up.</p>'}`; },
    about: aboutHtml,
    rating: k => { const { s, v } = itemOf(k); return v.apart || LOOKING ? null : { stars: v.stars, html: starButtons(s.k, v.stars) }; },
    isBook: k => !!itemOf(k).s.book, isOpen: k => exists(k) && itemOf(k).v.toSort, exists,
    states: k => { const { s, v } = itemOf(k); return [v.apart ? '' : ov(s).status, !v.apart && 'mine', v.ignored && 'ignore', !v.apart && v.hidden && 'hide'].filter(Boolean); },
    mark: (k, action) => ({ done: markOne(k, action), text: $('#done-text').textContent }), undo: undoLast, closed: () => { render(); const row = sorter.current && $(`#list .row[data-key="${CSS.escape(sorter.current)}"]`); if (row) goTo(row); },
  });
