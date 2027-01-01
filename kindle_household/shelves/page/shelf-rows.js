  // One series, single book, loan or suggestion as a row, and what is under it when it is open.
  function strip(s, v) {
    const n = v.n, hi = v.hi;
    if (!hi && !n) return '';
    const total = Math.max(n || 0, hi || 0);
    const cap = 48;
    const shown = Math.min(total, cap);
    let html = ''; const said = [];
    for (let i = 1; i <= shown; i++) {
      const st = s.pos[String(i)];
      let cls = 'cell', label = i;
      const preDate = v.pre[String(i)];
      const is = (name, what) => { cls += ' ' + name; said.push([what, i]); };
      if (st === 'A') is('borrow', 'borrowed now');
      else if (st) is('have', 'have');
      else if (preDate != null) is('soon', 'announced');
      else if (hi != null && i < hi) is('gap', 'missing');
      else if (hi != null && i === v.nextOut && v.readThrough == null) is('next', 'next');
      else if (v.readThrough != null && i === v.nextForReader) is('next', 'next');
      else is('out', 'not in the library');
      const isRead = (v.readThrough != null && i <= v.readThrough) || v.marks.has(i);
      if (isRead) is('rd', 'read');
      if (v.readThrough != null && i === v.readThrough) { cls += ' marker'; }
      html += `<i class="${cls}" title="Book ${i}${st ? ' · ' + STL[st] : (preDate != null ? ' · pre-order, ' + (fmtDate(preDate) || 'date TBA') : '')}${isRead ? ' · read' : ''}">${label}</i>`;
    }
    if (total > cap) html += `<span class="more">+${total - cap} more</span>`;
    return `<div class="strip" role="img" aria-label="${stripText(said)}">${html}</div>`;
  }

  function coverImg(s, v, height, cls = 'cover') {
    const at = coverPos(s.cv, [v.nextForReader, v.nextOutR, v.nextOut, v.coming && v.coming.num]);
    return at == null ? `<span class="${cls} blank" aria-hidden="true"></span>` : `<img class="${cls}" src="${/^https:\/\//.test(s.cv[at]) ? esc(s.cv[at]) : `https://m.media-amazon.com/images/I/${esc(s.cv[at])}._SY${height}_.jpg`}" alt="" loading="lazy"${s.book ? '' : ` title="${at === '*' ? 'Newest book' : 'Book ' + at}"`}>`;
  }
  // A reader's own rating: shown, and five buttons to give it. The one that is set takes it away again.
  const starsShown = n => n ? `<span class="rated" role="img" aria-label="${n} of 5 stars">${'★'.repeat(n)}${'☆'.repeat(5 - n)}</span>` : '';
  const starButtons = (k, n) => `<span class="stars">${[1, 2, 3, 4, 5].map(i => `<button type="button" class="${i <= n ? 'on' : ''}" data-stars="${i}" data-of="${esc(k)}" aria-pressed="${i === n}" aria-label="${i} of 5 stars${i === n ? ', press to remove' : ''}">${i <= n ? '★' : '☆'}</button>`).join('')}</span>`;
  function rowHead(s, v) {
    const au = s.au ? `<span class="au">${esc(s.au.split(';')[0])}</span>` : '';
    const g = genreOf(s); const gtag = g ? `<span class="genre" title="${esc((s.cats || []).join(' · ') || 'set by you')}">${esc(g)}</span>` : '';
    const meta = [];
    if (s.book) {
      if (s.last) meta.push(`added ${fmtDate(s.last)}`);
      if (s.book.f) meta.push(s.book.f.map(esc).join(' + ')); else if (s.book.bd === 'A') meta.push('audiobook'); else if (s.book.ph) meta.push('print');
      if (s.book.sd && SECOND) meta.push(`on ${esc(SECOND.name)}’s devices`);
    } else {
      meta.push(`${s.books.length === 1 ? '1 title' : s.books.length + ' titles'}`);
      meta.push(`last activity ${fmtDate(s.last)}`);
      if (s.audio) meta.push('audiobook');
      if (s.onk && SECOND) meta.push(`${s.onk} on ${esc(SECOND.name)}’s devices now`);
      if (s.readn) meta.push(`${s.readn} flagged read by Amazon`);
      if (s.others && OTHER && v.unfiled) meta.push(`${esc(OTHER)} reads this too`);   // a sign from their devices; once taken, the marks say it
    }
    if (v.own === 'both') meta.push(LOOKING ? `read by ${esc(READERS.map(r => r.name).join(' and '))}` : 'marked: both of you read this');
    else if (v.own && !LOOKING) meta.push(`marked ${v.own === ME ? 'yours' : esc(OTHER) + '’s'}`);
    if (v.stars) meta.unshift(starsShown(v.stars));
    if (v.note) meta.push(`note: ${esc(v.note)}`);
    return `<div class="row-head">
      ${coverImg(s, v, 160)}<div class="title-block"><h2 class="title"><button class="open" type="button" id="open-${esc(s.k)}" aria-expanded="${openKey === s.k}">${esc(s.t)}</button> ${au}${gtag}</h2><div class="where">${v.where || 'Not part of a series'}</div>${stopLine(s, v)}</div>
      ${LOOKING ? `<span class="pill ${v.pillClass}">${esc(v.pillText)}</span>` : `<button class="pill ${v.pillClass}" type="button" data-status="${esc(s.k)}" aria-haspopup="dialog" aria-label="${esc(v.pillText)}. ${v.apart ? 'Say if it is yours' : 'Change status'}">${esc(v.pillText)} <span aria-hidden="true">▾</span></button>`}
      ${strip(s, v)}
      <div class="meta">${meta.map(m => `<span>${m}</span>`).join('')}</div>
    </div>`;
  }

  // Marked on a single book that later went into a series, it is still filed under the book.
  const stopBooks = s => s.book ? [] : s.books.filter(b => (store.overrides[b.a] || {}).stop);
  function stopOf(s) {
    const own = ov(s).stop, [b] = own ? [] : stopBooks(s);
    return own || (b ? { ...store.overrides[b.a].stop, b: b.p ?? null } : null);
  }
  const readingNow = (s, v) => s.book ? null : v.readThrough != null ? v.readThrough + 1 : v.hi;
  const isRead = (s, v, b) => !!b.read || (s.book ? v.read : (b.p != null && (v.readThrough != null && b.p <= v.readThrough || v.marks.has(b.p))) || v.asins.has(b.a));
  const nowIn = (s, v) => placeIn(s.books, b => isRead(s, v, b));
  function whereAt(k) {
    const { s, v } = itemOf(k), b = nowIn(s, v);
    return b && { b: s.book ? null : b.p ?? null, c: placeText(b.at) };
  }
  function stopLine(s, v) {
    if (ov(s).status === 'finished') return '';
    const stop = stopOf(s);
    if (stop) return `<div class="where stop">Stopped at <b>${esc(stopText(stop))}</b> <span class="dim">(noted ${fmtDate(stop.d)})</span></div>`;
    const b = nowIn(s, v);
    if (b) return `<div class="where stop">You are at <b>${esc(stopText({ b: s.book ? null : b.p ?? null, c: placeText(b.at) }))}</b>${b.at.d ? ` <span class="dim">(${fmtDate(b.at.d)})</span>` : ''}</div>`;
    return v.kind === 'paused' ? '<div class="where stop dim">No stopping place noted</div>' : '';
  }

  // ---------- synopses ----------
  const longOpen = new Set();   // synopses shown in full; kept here because every change draws the list again
  const synopsis = (k, text) => text ? `<div class="syn${longOpen.has(k) ? ' open' : ''}" data-syn="${esc(k)}"><p>${esc(text)}</p><button class="syn-more" type="button" aria-expanded="${longOpen.has(k)}">${longOpen.has(k) ? 'Less' : 'More'}</button></div>` : '';
  // "More" only where lines are cut off. All measured before any is changed, or each would cost a layout.
  function trimMore() {
    const closed = $$('.syn:not(.open)').map(el => [$('.syn-more', el), $('p', el).scrollHeight > $('p', el).clientHeight + 1]);
    closed.forEach(([button, cut]) => { button.hidden = !cut; });
  }

  // ---------- recommendations ----------
  const recsOf = dismissed => (DATA.recs || []).filter(r => !!(store.overrides[r.k] || {}).hidden === dismissed);
  function recRows(dismissed) {
    const t = q.trim().toLowerCase();
    return recsOf(dismissed).filter(r => !t || [r.t, r.au, r.s].join(' ').toLowerCase().includes(t)).map(r => {
      const link = r.a ? amzDp(r.a) : amzSearch(r.t + ' ' + (r.au || ''));
      const facts = [r.s && r.s !== r.t ? 'Series: ' + esc(r.s) : '', r.r ? Number(r.r).toFixed(1) + ' of 5 on Hardcover' : ''].filter(Boolean).join(' · ');
      return `<section class="row rec" data-key="${esc(r.k)}">
        ${r.img ? `<img class="cover" src="${esc(r.img)}" alt="" loading="lazy">` : '<span class="cover blank" aria-hidden="true"></span>'}
        <div class="rec-text"><h2 class="title">${esc(r.t)} ${r.au ? `<span class="au">${esc(r.au)}</span>` : ''}</h2>
          <div class="where">Because you read <b>${r.why.map(esc).join('</b>, <b>')}</b></div>${facts ? `<div class="meta">${facts}</div>` : ''}
          ${synopsis(r.k, r.sy)}
          <div class="rec-do"><a class="btn" href="${link}" target="_blank" rel="noopener">${r.a ? 'Open' : 'Find'} on Amazon ↗</a>${dismissed ? `<button class="btn" type="button" data-restore="${esc(r.k)}" data-title="${esc(r.t)}">Bring back</button>` : `<button class="btn quiet" type="button" data-dismiss="${esc(r.k)}" data-title="${esc(r.t)}">Not for me</button>`}</div></div></section>`;
    }).map(html => ({ html }));
  }

  // ---------- borrowed books ----------
  const atText = b => `At ${esc(placeText(b.at))}${b.at.d ? ` on ${fmtDate(b.at.d)}` : ''}`;
  const takeButton = s => !home ? '' : mineAlready(s) ? '<span class="dim">On your shelf too</span>' : `<button class="btn" type="button" data-take="${esc(s.k)}" aria-label="Mine too: ${esc(s.t)}">Mine too</button>`;
  const giveButton = (s, b) => LOOKING ? '' : `<button class="btn give" type="button" data-give="${esc(b.a)}" data-of="${esc(s.k)}" aria-label="Return ${esc(b.t)}">Return</button>`;
  const claimButtons = (s, v) => LOOKING ? takeButton(s) : claimChoices(v).map(([does, text]) => `<button class="btn" type="button" data-who="${does}" data-of="${esc(s.k)}" aria-label="${text}: ${esc(s.t)}">${text}</button>`).join('');
  const loans = asked => loansOf([...rowsIn(DATA), ...rowsIn(lent())], { genreOf, isRead, other: OTHER, ...asked });
  function loanRow({ b, s, v }) {
    const own = s.book ? s : { ...s, cv: (s.cv || {})[b.p] ? { [b.p]: s.cv[b.p] } : null };   // the cover of another book would mislead here
    const facts = [!s.book && esc(s.t) + (b.p != null ? `, book ${b.p}` : ''), v.own === 'both' && 'Both of you', v.kind !== 'borrow' && (!v.apart || v.ignored) && esc(v.pillText), isRead(s, v, b) && 'Read', b.d && `borrowed ${fmtDate(b.d)}`, b.sd && SECOND && `on ${esc(SECOND.name)}’s devices`].filter(Boolean);
    return `<section class="row rec loan" data-key="${esc(b.a)}">${coverImg(own, v, 160)}
      <div class="rec-text"><h2 class="title">${esc(b.t)} ${s.au ? `<span class="au">${esc(s.au.split(';')[0])}</span>` : ''}</h2>
        <div class="where">${[...new Set(facts)].join(' · ')}</div>${b.at ? `<div class="at">${atText(b)}</div>` : ''}
        <div class="rec-do">${giveButton(s, b)}${claimButtons(s, v)}</div></div></section>`;
  }

  const moreOpen = new Set();
  function fieldsForm(s, v) {
    const o = ov(s), stop = stopOf(s) || { b: null, c: '' }, id = esc(s.k), maxN = Math.max(v.n || 0, v.hi || 0, 1);
    const options = (now, list) => list.map(([value, text]) => `<option value="${value}"${value === now ? ' selected' : ''}>${text}</option>`).join('');
    const statuses = [['auto', s.book ? 'None' : 'Automatic'], ...(v.back ? [['back', 'Finished before, new book since']] : []),
      ['finished', s.book ? 'Finished (liked it)' : 'Finished (back when there is a new book)'], ['dropped', 'Dropped (didn’t like it)'], ...(s.book ? [] : [['paused', 'Paused']])];
    return `<form class="controls" data-key="${id}">
      ${s.book ? '' : `<div class="field"><label for="stop-${id}">Stopped in book</label><input type="number" id="stop-${id}" name="stopb" min="0" max="9999" step="any" value="${stop.b ?? ''}" placeholder="${readingNow(s, v) ?? ''}"></div>`}
      <div class="field"><label for="${s.book ? 'stop' : 'chapter'}-${id}">Stopped at chapter</label><input type="text" class="chapter" id="${s.book ? 'stop' : 'chapter'}-${id}" name="stopc" maxlength="200" autocomplete="off" value="${esc(stop.c)}" placeholder="e.g. 12"></div>
      <div class="field"><label for="status-${id}">Status</label><select id="status-${id}" name="status">${options(v.back ? 'back' : o.status || 'auto', statuses)}</select></div>
      ${v.toSort ? '' : `<div class="field" role="group" aria-labelledby="who-${id}"><span class="label" id="who-${id}">Whose it is: ${whoseIs(v.own, WHO)}</span><span class="who">${readerChoices(v).map(([does, text]) => `<button class="btn" type="button" data-who="${does}">${text}</button>`).join('')}</span></div>`}
      ${v.apart ? '' : `<div class="field" role="group" aria-labelledby="stars-${id}"><span class="label" id="stars-${id}">Your rating</span>${starButtons(s.k, v.stars)}</div>`}
      <div class="field"><label for="genre-${id}">Genre</label><input type="text" class="short" id="genre-${id}" name="genre" list="genres" maxlength="200" value="${esc(o.genre || '')}" placeholder="${esc(s.g || 'e.g. LitRPG')}"></div>
      <div class="field grow"><label for="note-${id}">Note</label><input type="text" id="note-${id}" name="note" maxlength="2000" value="${esc(o.note || '')}" placeholder="${s.book ? 'e.g. lent to a friend' : 'e.g. got repetitive after book 6'}"></div>
      ${v.apart ? '' : `<button class="btn quiet" type="button" data-act="hide">${v.hidden ? 'Unhide' : 'Hide from shelf'}</button>`}
      <span class="hint">Saved as you change it.</span>
      ${s.book ? '' : `<details class="more" data-more="${id}"${moreOpen.has(s.k) ? ' open' : ''}><summary>Type “finished through” as a number</summary><div class="field"><label for="on-${id}">Finished through book</label><input type="number" id="on-${id}" name="on" min="0" max="${maxN + 50}" step="1" value="${o.on != null ? esc(o.on) : ''}" placeholder="${v.readThrough != null ? v.readThrough : (s.rt != null ? s.rt : (v.hi != null ? v.hi : ''))}"></div><span class="hint">Blank goes by Amazon’s read flag, or by the latest book in the library.</span></details>`}
    </form>`;
  }
  // Only for a single book: the series it belongs to, when Amazon does not say so. Two values that go together, so it has a button.
  // home: the series the app put a set in by its title, for when that is wrong.
  function placeForm(b, home) {
    const guess = home ? { s: home.t, n: b.r || b.p } : guessPlace(b.t, b.au, SERIES), id = esc(b.a);
    return `<form class="controls place" data-asin="${id}" data-title="${esc(b.t)}">
      <div class="field grow"><label for="in-${id}">Part of a series</label><input type="text" id="in-${id}" name="series" list="all-series" required maxlength="200" autocomplete="off" value="${esc(guess.s)}" placeholder="Pick one, or type a new name"></div>
      <div class="field"><label for="no-${id}">Book number</label><input type="text" id="no-${id}" name="number" pattern="\\s*\\d{1,4}(\\.\\d+|\\s*[\\-–]\\s*\\d{1,4})?\\s*" title="A number, or 1-5 for a set" autocomplete="off" value="${[guess.n ?? ''].flat().join('-')}" placeholder="e.g. 3 or 1-5"></div>
      <button class="btn" type="submit">Put it there</button></form>`;
  }

  function rowBody(s, v, inSheet) {
    const rows = s.books.map(b => {
      const p = b.p != null ? b.p : (b.r ? `${b.r[0]}–${b.r[1]}` : (b.o ? 'set' : '—'));
      const rdOn = s.book ? v.read : b.p != null ? ((v.readThrough != null && b.p <= v.readThrough) || v.marks.has(b.p)) : b.r ? rangeRead(b, v) : v.asins.has(b.a);
      const rdBox = `<td class="rdc"><label class="hit"><input type="checkbox"${rdOn ? ' checked' : ''}${LOOKING || s.book && b.read ? ' disabled' : ''} data-rdbook="${esc(b.a)}" data-num="${b.p != null ? b.p : ''}" data-key="${esc(s.book ? SA_KEY : s.k)}" title="${s.book && b.read ? 'Amazon has this flagged as read' : 'Mark this book read'}" aria-label="Read: ${esc(b.t)}"></label></td>`;
      const tags = (b.st === 'A' ? '<span class="tag borrow">borrowed now</span>' : '') + (b.read ? '<span class="tag done">read</span>' : '') + (b.sd && SECOND ? `<span class="tag">on ${esc(SECOND.name)}’s devices</span>` : '') + (b.md ? `<span class="tag">on ${esc(FIRST.name)}’s device</span>` : '') + (b.sh ? '<span class="tag">from the other Amazon account</span>' : '') + (b.bd === 'A' ? '<span class="tag audio">audio</span>' : '') + (b.bd === 'H' && !b.ph ? '<span class="tag">print</span>' : '');
      return { at: b.p != null ? b.p : (b.r ? b.r[0] : 9998),
        html: `<tr>${rdBox}<td class="p">${esc(p)}</td><td><a class="amz" href="${bookUrl(b.a, b.t, s.au)}" target="_blank" rel="noopener">${esc(b.t)}</a>${goneTag(b.a)}${tags}${placedTag(b)}${b.at ? `<div class="at">${atText(b)}</div>` : ''}${canReturn(b) ? giveButton(s, b) : ''}</td><td class="s">${b.ph ? 'In print' : STL[b.st] || ''}</td><td class="d">${esc(b.d)}</td></tr>` };
    });
    // positions not in the library: Amazon's own title + link where the series page gave us one, a search otherwise
    const it = s.it || {};
    for (let i = 1; i <= (v.n || 0); i++) {
      if (s.pos[String(i)] != null) continue;
      const item = it[String(i)] || [];
      const asin = item[0], title = item[1];
      const preDate = v.pre[String(i)];
      const done = (v.readThrough != null && i <= v.readThrough) || v.marks.has(i);
      const href = asin ? bookUrl(asin, title || s.t + ' book ' + i, s.au) : amzSearch(s.t + ' book ' + i);
      const tg = `<span class="tag miss">not in your library</span>` + goneTag(asin)
        + (preDate != null ? `<span class="tag">pre-order${preDate ? ' · ' + fmtDate(preDate) : ''}</span>` : '');
      rows.push({ at: i, html: `<tr class="miss"><td class="rdc"><label class="hit"><input type="checkbox"${done ? ' checked' : ''}${LOOKING ? ' disabled' : ''} data-rdbook="${esc(asin || '')}" data-num="${i}" data-key="${esc(s.k)}" title="Mark this book read" aria-label="Read: book ${i}"></label></td><td class="p">${i}</td><td><a class="amz" href="${href}" target="_blank" rel="noopener">${esc(title || ('Book ' + i))}</a>${tg}</td><td class="s">—</td><td class="d"></td></tr>` });
    }
    const rowsHtml = rows.sort((a, b) => a.at - b.at).map(r => r.html).join('');
    const total = Math.max(v.n || 0, v.hi || 0, 0);
    let pick = '';
    if (total && !LOOKING) {
      let cells = '';
      for (let i = 1; i <= total; i++) {
        const own = s.pos[String(i)] != null;
        const done = (v.readThrough != null && i <= v.readThrough) || v.marks.has(i);
        cells += `<button type="button" class="cell${own ? ' own' : ''}${done ? ' rd' : ''}" data-mark="${i}" data-key="${esc(s.k)}" aria-pressed="${done}" title="Book ${i}${own ? ' · in your library' : ' · not in your Kindle library'}${done ? ' · read' : ''}">${i}</button>`;
      }
      pick = `<div class="pick-wrap"><div class="pick-label">Mark what you’ve read</div><div class="strip pick">${cells}</div>
        <div class="pick-hint">Click a number when you have read it, in print or another app too. A run from the start counts as “finished through”; anything past it shows as “also read”.</div></div>`;
    }
    const seriesLink = s.book ? `<a class="btn" href="${bookUrl(s.k, s.t, s.au)}" target="_blank" rel="noopener">${!Object.hasOwn(DEAD, s.k) ? 'Open on Amazon' : DEAD[s.k] ? 'Open on Hardcover' : 'Find on Amazon'} ↗</a>` : /^B[A-Z0-9]{9}$/.test(s.made ? s.sid : s.k) ? `<a class="btn" href="${amzDp(s.sid || s.k)}" target="_blank" rel="noopener">Whole series on Amazon ↗</a>` : '';
    const nb = s.nextb && s.nextb.asin ? amzDp(s.nextb.asin) : null;
    const cb = v.coming && v.coming.asin ? amzDp(v.coming.asin) : null;
    const next = v.nextOut ? `<a class="btn" href="${nb || amzSearch(s.t + ' book ' + v.nextOut)}" target="_blank" rel="noopener">${nb ? 'Open' : 'Find'} Book ${v.nextOut} on Amazon ↗</a>` : (v.coming ? `<a class="btn" href="${cb || amzSearch(s.t + ' book ' + v.coming.num)}" target="_blank" rel="noopener">Book ${v.coming.num} pre-order ↗</a>` : '');
    return `<div class="row-body">
      ${v.toSort || inSheet ? '' : synopsis(s.k, s.sy || (s.book || {}).sy)}
      <div class="links">${next}${seriesLink}${lookups(s.t, s.au, s.book ? 'book' : 'series')}</div>
      ${LOOKING ? inSheet ? `<div class="links">${takeButton(s)}</div>` : '' : fieldsForm(s, v)}
      ${pick}
      <div class="tbl-wrap"><table class="books"><thead><tr><th class="rdc">Read</th><th>#</th><th>Title</th><th>How</th><th>Added</th></tr></thead><tbody>${rowsHtml}</tbody></table></div>
      ${LOOKING ? '' : s.book ? placeForm(s.book) : s.books.filter(b => b.lo && !placeOf(b.a)).map(b => placeForm(b, s)).join('')}
    </div>`;
  }

  const fileAs = v => `<div class="file-as">Is it yours?
    ${readerChoices(v).map(([does, text]) => `<button class="btn" type="button" data-who="${does}">${text}</button>`).join('')}</div>`;
