// What the Settings page says, as html made from what the server answered (settings.py).
// pages.py puts this file into the page; tests/page-settings.test.js runs it in node.
const escHtml = s => String(s == null ? '' : s).replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const GOING = ['asking', 'code', 'checking', 'found'];
const day = at => at ? new Date(at).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '';
const button = (does, text, { kind = '', of = '', off = false } = {}) => `<button class="btn${kind}" type="button" data-do="${does}"${of && ` data-of="${escHtml(of)}"`}${off ? ' disabled' : ''}>${text}</button>`;

// How connecting goes, for the reader it is about. c: {state, code, until, account, text, same}; now: seconds.
function connectPanel(c, reader, now) {
  const stop = button('cancel', 'Cancel', { of: reader.id });
  if (c.state === 'asking') return `<div class="steps" role="status"><p>Asking Amazon for a code…</p>${stop}</div>`;
  if (c.state === 'code') return `<div class="steps"><p>1. Open <a href="https://www.amazon.com/code" target="_blank" rel="noopener">amazon.com/code</a> and sign in as <b>${escHtml(reader.name)}</b>.</p>
    <p>2. Enter this code:</p><p class="code" aria-label="Code ${escHtml([...c.code].join(' '))}">${escHtml(c.code)}</p>
    <p class="dim">This page notices it by itself. The code works for another ${Math.max(1, Math.ceil((c.until - now) / 60))} min.</p>${stop}</div>`;
  if (c.state === 'checking') return `<div class="steps" role="status"><p>Signed in${c.account ? ` as <b>${escHtml(c.account)}</b>` : ''}. Trying out what it can do…</p></div>`;
  if (c.state === 'found') return `<div class="steps" role="status"><p>Amazon says this is the account of</p><p class="who-is">${escHtml(c.account || 'somebody it does not name')}</p><p>${escHtml(c.text)}</p>
    ${c.same ? `<p class="bad">This is the account ${escHtml(c.same)} is connected with. Sign out at Amazon first to use another one.</p>` : ''}
    <p>Use it for <b>${escHtml(reader.name)}</b>?</p><div class="do">${button('confirm', 'Use this account', { kind: c.same ? '' : ' go', of: reader.id })}${button('cancel', 'No, stop', { kind: c.same ? ' go' : '', of: reader.id })}</div></div>`;
  return c.text ? `<p class="${c.state === 'failed' ? 'bad' : 'good'}" role="status">${escHtml(c.text)}</p>` : '';
}

function accountLine(r) {
  const a = r.account;
  if (!a) return `<p class="dim">${r.first ? 'Not connected. The library is read from this account, so nothing works without it.' : 'Not connected. Needed for this reader’s own place in each book, and for the collections on a Kindle that belongs to this account.'}</p>`;
  const who = a.name ? ` as <b>${escHtml(a.name)}</b>` : '';
  return a.ok ? `<p>Amazon: connected${who} <span class="dim">· worked ${day(a.checked)}</span></p>`
    : `<p class="bad">Amazon: the sign-in${who} no longer works. ${escHtml(a.why)}</p>`;
}

function readerCard(r, doc, now) {
  const may = doc.you.admin || r.you, c = doc.connect && doc.connect.person === r.id ? doc.connect : null, going = c && GOING.includes(c.state);
  const busy = doc.connect && GOING.includes(doc.connect.state);
  if (!doc.you.admin) doc = { ...doc, users: [], devices: [] };   // the server keeps these to who may change them
  const users = `<label>Home Assistant user <select data-field="user" data-of="${escHtml(r.id)}"><option value="">Nobody yet</option>${doc.users.map(u => `<option value="${escHtml(u.id)}"${u.id === r.user ? ' selected' : ''}>${escHtml(u.name)}</option>`).join('')}</select></label>`;
  const kindle = !r.first && (doc.devices.length || r.kindle) ? `<label>Their Kindle, when it is on another Amazon account <select data-field="kindle" data-of="${escHtml(r.id)}"><option value="">None</option>${[...(r.kindle && !doc.devices.some(d => d.id === r.kindle) ? [{ id: r.kindle }] : []), ...doc.devices].map(d => `<option value="${escHtml(d.id)}"${d.id === r.kindle ? ' selected' : ''}>${escHtml(d.id)}${d.books ? ` (${d.books} books)` : ''}</option>`).join('')}</select></label>` : '';
  return `<section class="card reader"><h3>${escHtml(r.name)}${r.you ? ' <span class="dim">(you)</span>' : ''}</h3>
    ${accountLine(r)}${c ? connectPanel(c, r, now) : ''}
    <div class="do">${may && !going ? button('start', r.account ? 'Connect Amazon again' : 'Connect Amazon', { kind: !r.account || !r.account.ok ? ' go' : '', of: r.id, off: !!busy }) : ''}${!r.user && !doc.readers.some(x => x.you) ? button('me', 'This is me', { of: r.id }) : ''}${doc.you.admin && r.empty && !r.account && !going ? button('leave', 'Remove', { kind: ' quiet', of: r.id }) : ''}</div>
    ${doc.you.admin ? `<details><summary>More about ${escHtml(r.name)}</summary>${users}${kindle}</details>` : ''}</section>`;
}

const field = (name, label, value, more = '') => `<div class="line"><label for="f-${name}">${label}</label><input id="f-${name}" name="${name}" value="${escHtml(value)}" ${more}></div>`;
const secret = (name, label, kept) => `<div class="line"><label for="f-${name}">${label}</label><input id="f-${name}" name="${name}" type="password" autocomplete="off" placeholder="${kept ? 'Saved. Type to replace it' : ''}"></div>`;
const save = (text = 'Save') => `<div class="do"><button class="btn" type="submit">${text}</button><span class="told" role="status"></span></div>`;

// {name of the part of the page: its html}, '' for one that is not shown.
function settingsParts(doc, now) {
  const me = doc.readers.find(r => r.you), admin = doc.you.admin, m = doc.mail;
  const trouble = [...(doc.trouble || []), ...(doc.last_sync && doc.last_sync.ok === false ? [`The last weekly sync failed: ${doc.last_sync.error}`] : [])];
  return {
    intro: !doc.readers.length ? (admin ? '<p>Start by adding who reads here, first the one whose Amazon account has the library.</p>' : '<p>Nothing is set up yet. Ask somebody who manages Home Assistant to open this page.</p>')
      : !me ? `<p><b>Hello ${escHtml(doc.you.name)}.</b> Which reader are you? Press “This is me”, and your own shelf opens from then on.</p>`
      : !doc.library && !doc.readers[0].account ? `<p>Connect the Amazon account of ${escHtml(doc.readers[0].name)}, or bring your data from another installation (below).</p>`
      : !doc.library ? '<p>The library is being read for the first time. That can take an hour; your shelf opens when it is done.</p>' : '',
    trouble: trouble.map(t => `<p class="bad">${escHtml(t)}</p>`).join(''),
    readers: doc.readers.map(r => readerCard(r, doc, now)).join('')
      + (admin && doc.readers.length < doc.most ? `<form class="card" data-form="join"><h3>Add a reader</h3>${field('name', 'Name', '', 'required maxlength="40" autocomplete="off"')}${save('Add reader')}</form>` : ''),
    emails: !me ? '' : `<form class="card" data-form="emails"><h2>Your emails</h2><label class="check"><input type="checkbox" name="alerts"${me.alerts ? ' checked' : ''}> Email me the morning a pre-ordered next book comes out</label>
      ${field('email', 'Your email address', me.email, 'type="email" autocomplete="email"')}${m.host ? '' : '<p class="dim">Nothing is sent until a mail server is set below.</p>'}${save()}</form>`,
    collections: !admin || !doc.readers.length ? '' : `<section class="card"><h2>Kindle collections</h2><label class="check"><input type="checkbox" data-switch="collections"${doc.collections ? ' checked' : ''}> Keep a collection for each reader on the Kindles</label>
      <p class="dim">Books go into “${escHtml(doc.readers[0].name)}”, “${escHtml(doc.readers[0].name)} paused” and so on, as they are marked here. A Kindle shows only what its own Amazon account has, so every connected account gets all of them.${doc.readers.some(r => !r.account) ? ` Not connected yet: ${doc.readers.filter(r => !r.account).map(r => escHtml(r.name)).join(' and ')}.` : ''} Collections you made yourself are left alone.</p><span class="told" role="status"></span></section>`,
    mail: !admin || !doc.readers.length ? '' : `<form class="card" data-form="mail"><h2>Mail server</h2><div class="pair">${field('host', 'Server', m.host || '', 'autocomplete="off" placeholder="mail.example.com"')}${field('port', 'Port', m.port || 25, 'type="number" min="1" max="65535" inputmode="numeric"')}</div>
      <fieldset class="radios"><legend>Encryption</legend>${[['none', 'None'], ['starttls', 'STARTTLS'], ['tls', 'TLS']].map(([v, t]) => `<label class="check"><input type="radio" name="security" value="${v}"${(m.security || 'none') === v ? ' checked' : ''}> ${t}</label>`).join('')}</fieldset>
      ${field('from', 'Emails come from', m.from || '', 'type="email" placeholder="kindle@example.com"')}${field('to', 'The weekly summary and problems go to', m.to || '', 'type="email"')}
      <details${m.user ? ' open' : ''}><summary>Sign in to the server (optional)</summary>${field('user', 'User name', m.user || '', 'autocomplete="off"')}${secret('password', 'Password', m.password)}</details>
      <div class="do"><button class="btn" type="submit">Save</button>${button('test-mail', 'Send a test email', { off: !m.host })}<span class="told" role="status"></span></div></form>`,
    more: !admin ? '' : `<details class="card"><summary>Suggestions from Hardcover</summary><form data-form="hardcover"><p class="dim">With a free account at hardcover.app you get synopses and “You might like”. Copy the token from its settings, under API.</p>${secret('token', 'Token', doc.hardcover)}${save()}</form></details>
      <details class="card"${!doc.readers.length ? ' open' : ''}><summary>Bring data from another installation</summary><form data-form="database"><p class="dim">Choose its file <b>shelves.db</b>. It replaces the marks and shelves here; what is here now is kept aside. Accounts are connected again with a code. Stop the other installation first, or both send emails and change the Kindle collections.</p>
      <div class="line"><label for="f-file">Database file</label><input id="f-file" name="file" type="file" accept=".db" required></div>${doc.importing ? '<p role="status">Waiting for its turn…</p>' : doc.imported ? `<p class="dim">Last brought in ${day(doc.imported.at)}: ${doc.imported.marks} marks.</p>` : ''}${save('Upload and replace')}</form></details>
      ${doc.integration ? `<details class="card"><summary>Home Assistant integration by hand</summary><p class="dim">Home Assistant finds the app by itself once the integration is installed. Only when it does not, enter this:</p><dl><dt>Host</dt><dd><code>${escHtml(doc.integration.host)}</code></dd><dt>Port</dt><dd><code>${doc.integration.port}</code></dd><dt>Key</dt><dd><code class="key" hidden>${escHtml(doc.integration.key)}</code>${button('show-key', 'Show')}</dd></dl></details>` : ''}`,
  };
}
// Whether something is going on that the page has to keep looking at.
const mustLook = doc => !!(doc.importing || doc.connect && GOING.includes(doc.connect.state) || !doc.library && doc.readers.some(r => r.account));
if (typeof module !== 'undefined') module.exports = { connectPanel, settingsParts, mustLook };
