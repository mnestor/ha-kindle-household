// Giving a borrowed book back from its row. The server does it (returns.py); this asks first and tells how it went.
// pages.py puts this file into the page; tests/page-return.test.js runs it in node.
const canReturn = b => b.st === 'A';   // on loan from Kindle Unlimited; a book shared from the other account is not
// own: a reader's id, 'both' or ''; readers: [{id, name, app}], app: their Amazon account is connected, so their place can be read.
function returnQuestion(b, own, readers) {
  const its = readers.filter(r => own === 'both' || r.id === own), alone = readers.length < 2;
  const who = !its.length ? 'Nobody has filed this book yet.' : alone ? '' : own === 'both' ? 'You both read this one.' : `This is ${its[0].name}’s book.`;
  return { title: `Return ${b.t}?`, text: [who, b.sd && !alone ? `It is on a device of ${readers[1].name} now.` : '', its.some(r => r.app) ? 'The reading place is saved first.' : '', 'To read it again you have to borrow it again.'].filter(Boolean).join(' ') };
}

// box: the <dialog>; giveBack(asin, sure) asks the server; the outcome comes back through told().
function createReturn({ box, readers, giveBack, esc }) {
  let asin = null;
  const draw = (title, text, buttons) => { box.innerHTML = `<h2 id="return-title">${esc(title)}</h2><p role="status">${esc(text)}</p><div class="sheet-end">${buttons}</div>`; };
  const button = (act, text, kind = '') => `<button class="btn${kind}" type="button" data-return="${act}">${text}</button>`;
  let title = '';
  box.addEventListener('click', e => {
    const act = e.target.closest('[data-return]');
    if (!act) { if (e.target === box) box.close(); return; }
    if (act.dataset.return === 'close') { box.close(); return; }
    draw(title, 'Returning it. This takes about half a minute.', button('close', 'Close'));
    giveBack(asin, act.dataset.return === 'sure');
  });
  return {
    open(b, own) {
      const q = returnQuestion(b, own, readers); asin = b.a; title = b.t;
      draw(q.title, q.text, button('close', 'Keep it') + button('go', 'Return it'));
      box.showModal();   // the first button, Keep it, gets the focus
    },
    // Whether the box showed it; closed, or opened for another book since, the page has to say it.
    told(back) {
      if (!box.open || back.asin && back.asin !== asin) return false;
      draw(back.ok ? 'Returned' : 'Not returned', back.text + (back.ask ? ' Return it anyway?' : ''), button('close', back.ask ? 'Keep it' : 'Close') + (back.ask ? button('sure', 'Return anyway') : ''));
      return true;
    },
  };
}
if (typeof module !== 'undefined') module.exports = { canReturn, returnQuestion, createReturn };
