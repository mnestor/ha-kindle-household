// What the Settings page says, as html made from what the server answered (settings.py).
// pages.py puts this file into the page; tests/page-settings.test.js runs it in node.
if (typeof esc === 'undefined') globalThis.esc = require('./page-esc.js').esc;   // in node; in the page it is there already
const GOING = ['asking', 'code', 'checking', 'found'];
const day = at => at ? new Date(at).toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }) : '';
const button = (does, text, { kind = '', of = '', off = false } = {}) => `<button class="btn${kind}" type="button" data-do="${does}"${of && ` data-of="${esc(of)}"`}${off ? ' disabled' : ''}>${text}</button>`;

// How connecting goes, for the reader it is about. c: {state, code, until, account, text, same}; now: seconds.
function connectPanel(c, reader, now) {
  const stop = button('cancel', 'Cancel', { of: reader.id });
  if (c.state === 'asking') return `<div class="steps" role="status"><p>Asking Amazon for a code…</p>${stop}</div>`;
  if (c.state === 'code') return `<div class="steps"><p>1. Open <a href="https://www.amazon.com/code" target="_blank" rel="noopener">amazon.com/code</a> and sign in as <b>${esc(reader.name)}</b>.</p>
    <p>2. Enter this code:</p><p class="code" aria-label="Code ${esc([...c.code].join(' '))}">${esc(c.code)}</p>
    <p class="dim">This page notices it by itself. The code works for another ${Math.max(1, Math.ceil((c.until - now) / 60))} min.</p>${stop}</div>`;
  if (c.state === 'checking') return `<div class="steps" role="status"><p>Signed in${c.account ? ` as <b>${esc(c.account)}</b>` : ''}. Trying out what it can do…</p></div>`;
  if (c.state === 'found') return `<div class="steps" role="status"><p>Amazon says this is the account of</p><p class="who-is">${esc(c.account || 'somebody it does not name')}</p><p>${esc(c.text)}</p>
    ${c.same ? `<p class="bad">This is the account ${esc(c.same)} is connected with. Sign out at Amazon first to use another one.</p>` : ''}
    <p>Use it for <b>${esc(reader.name)}</b>?</p><div class="do">${button('confirm', 'Use this account', { kind: c.same ? '' : ' go', of: reader.id })}${button('cancel', 'No, stop', { kind: c.same ? ' go' : '', of: reader.id })}</div></div>`;
  return c.text ? `<p class="${c.state === 'failed' ? 'bad' : 'good'}" role="status">${esc(c.text)}</p>` : '';
}

function accountLine(r, doc) {
  const a = r.account;
  if (doc.shared && !r.first) return `<p class="dim">Uses the Amazon account of ${esc(doc.readers[0].name)}.</p>`;
  if (!a) return `<p class="dim">${r.first ? 'Not connected. The library is read from this account, so nothing works without it.' : 'Not connected. Needed for this reader’s own place in each book, and for the collections on a Kindle that belongs to this account.'}</p>`;
  const who = a.name ? ` as <b>${esc(a.name)}</b>` : '';
  return a.ok ? `<p>Amazon: connected${who} <span class="dim">· worked ${day(a.checked)}</span></p>`
    : `<p class="bad">Amazon: the sign-in${who} no longer works. ${esc(a.why)}</p>`;
}

function readerCard(r, doc, now) {
  const may = doc.you.admin || r.you, c = may && doc.connect && doc.connect.person === r.id ? doc.connect : null, going = c && GOING.includes(c.state);
  const busy = doc.connect && GOING.includes(doc.connect.state);
  if (!doc.you.admin) doc = { ...doc, users: [] };   // the server keeps these to who may change them
  const users = `<label>${loginOf(doc)} <select data-field="user" data-of="${esc(r.id)}"><option value="">Nobody yet</option>${doc.users.map(u => `<option value="${esc(u.id)}"${u.id === r.user ? ' selected' : ''}>${esc(u.name)}</option>`).join('')}</select></label>`;
  return `<section class="card reader"><h3>${esc(r.name)}${r.you ? ' <span class="dim">(you)</span>' : ''}</h3>
    ${accountLine(r, doc)}${c ? connectPanel(c, r, now) : ''}
    ${doc.you.admin && !r.user ? `<div class="details">${users}<p class="dim">Whose shelf this is: it opens for that login. Until one is chosen, others can look at it but nobody can change it.</p></div>` : ''}
    <div class="do">${may && !going && (r.first || !doc.shared) ? button('start', r.account ? 'Connect Amazon again' : 'Connect Amazon', { kind: !r.account || !r.account.ok ? ' go' : '', of: r.id, off: !!busy }) : ''}${doc.you.admin && r.empty && !r.account && !going ? button('leave', 'Remove', { kind: ' quiet', of: r.id }) : ''}</div><div class="sure"></div>
    ${doc.you.admin && r.user ? `<details><summary>More about ${esc(r.name)}</summary>${users}</details>` : ''}</section>`;
}

// Without Home Assistant a proxy signs people in, and the settings are the container's.
const loginOf = doc => doc.proxied ? 'Login' : 'Home Assistant login';
const field = (name, label, value, more = '') => `<div class="line"><label for="f-${name}">${label}</label><input id="f-${name}" name="${name}" value="${esc(value)}" ${more}></div>`;
const save = (text = 'Save', kind = '') => `<div class="do"><button class="btn${kind}" type="submit">${text}</button><span class="told" role="status"></span></div>`;

// The first reader is the administrator who connects Amazon; the others are chosen from who can log in.
function addForm(doc) {
  if (!doc.you.admin || doc.readers.length >= doc.most) return '';
  if (!doc.readers.length) return `<form class="card" data-form="begin"><h3>You and the library</h3><p class="dim">The library is read from this Amazon account. With Amazon Household that includes what others share with it.</p>${field('name', 'Your name on the shelves', doc.you.name, 'required maxlength="40" autocomplete="off"')}${save('Connect Amazon', ' go')}</form>`;
  const free = (doc.users || []).filter(u => !doc.readers.some(r => r.user === u.id));
  return `<form class="card" data-form="join"><h3>Who else reads?</h3>
    <div class="line"><label for="f-user">${loginOf(doc)}</label><select id="f-user" name="user"><option value="">Somebody without a login</option>${free.map(u => `<option value="${esc(u.id)}">${esc(u.name)}</option>`).join('')}</select>${doc.all_users ? '' : `<p class="dim">Somebody missing? They have to open ${doc.proxied ? 'the shelves once.' : 'Kindle once, or install the integration to see everybody.'}</p>`}</div>
    ${field('name', 'Name on the shelves', '', 'required maxlength="40" autocomplete="off"')}${save('Add')}</form>`;
}

function accountsPart(doc) {
  if (!doc.you.admin || doc.readers.length < 2) return '';
  const choice = (value, title, text) => `<label class="check choice"><input type="radio" name="shared" value="${value}" data-shared${(value === 'shared') === !!doc.shared ? ' checked' : ''}><span><b>${title}</b><br><span class="dim">${text}</span></span></label>`;
  const second = doc.readers.find(r => !r.first && r.account);
  return `<section class="card"><fieldset class="radios stack"><legend><h2>Amazon accounts</h2></legend>
    ${choice('own', 'Everybody has their own', 'Each reader connects their own account, and sees where they are in each book.')}
    ${choice('shared', 'We all use the same one', `Reading places and Amazon’s read marks are not used at all: Amazon keeps one per book for the whole account and does not say whose it is. You tick what you have read yourselves.${second ? ` The connection of ${esc(second.name)} is removed here; also remove its device “${esc(second.account.device || 'Kindle household')}” at Amazon.` : ''}`)}
    </fieldset><span class="told" role="status"></span></section>`;
}

// One reader can have a Kindle, a phone and a tablet. Where they are in a book is the same on all of them; this is about what is on which.
function devicesPart(doc) {
  if (!doc.you.admin || !doc.readers.length || !(doc.devices || []).length) return '';
  const holds = d => !d.books ? 'no books now' : `${d.books} book${d.books === 1 ? '' : 's'}${d.titles.length < d.books ? ', such as' : ':'} ${d.titles.map(t => `“${esc(t)}”`).join(' and ')}`;
  return `<section class="card"><h2>Kindles, phones and tablets</h2><p class="dim">A device belongs to the reader whose Amazon account it is in. Change that when somebody else uses it, such as a child, or when it says “Nobody here”. What is on a device goes on that reader’s shelf when the library is next read, and they can ignore it afterwards.</p>
    ${doc.devices.map((d, n) => `<div class="device"><p><b>${esc(d.name || d.called || 'Device ending in ' + d.id.slice(-4))}</b> <span class="dim">· ${holds(d)}</span></p><div class="two">
      <div><label for="dw-${n}">Whose</label><select id="dw-${n}" data-device="${esc(d.id)}" data-sets="person"><option value="">Nobody here</option>${doc.readers.map(r => `<option value="${esc(r.id)}"${r.id === d.person ? ' selected' : ''}>${esc(r.name)}</option>`).join('')}</select></div>
      <div><label for="dn-${n}">Name (optional)</label><input id="dn-${n}" data-device="${esc(d.id)}" data-sets="name" value="${esc(d.name)}" maxlength="60" autocomplete="off"></div></div></div>`).join('')}
    <span class="told" role="status"></span></section>`;
}

const configured = (doc, names) => doc.proxied ? `<p class="dim">To change this, set ${names.map(n => `<code>${n}</code>`).join(', ')} for the container and start it again.</p>`
  : '<p class="dim">To change this: Home Assistant, Settings, Apps, Kindle household, Configuration. Restart the app afterwards.</p>';
const DAYS = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];
function timesPart(doc) {
  if (!doc.you.admin || !doc.times || !doc.readers.length) return '';
  const at = job => `${doc.times[job][1]}:${String(doc.times[job][2]).padStart(2, '0')}`;
  return `<section class="card"><h2>When it runs</h2><p>The whole library is read every ${DAYS[doc.times.weekly[0]]} at ${at('weekly')}. The sign-in${doc.shared ? ' is' : ' and the reading places are'} looked at every day at ${at('keepalive')}, and emails about new books go out at ${at('mail-releases')}.</p>
    ${configured(doc, ['SYNC_DAY', 'SYNC_TIME', 'CHECK_TIME', 'RELEASE_MAIL_TIME'])}</section>`;
}

// Only shown here: it is set in the app's configuration, so a password is never typed into this page.
function mailPart(doc) {
  if (!doc.you.admin || !doc.readers.length) return '';
  const m = doc.mail, ready = m.host && m.from;
  const says = !m.host ? 'No mail server is set, so no emails are sent.'
    : !m.from ? `The sender is missing, so nothing is sent through ${esc(m.host)} yet.`
    : `Emails go through ${esc(m.host)}, from ${esc(m.from)}. The weekly summary goes to ${m.to ? esc(m.to) : 'nobody'}.`;
  return `<section class="card"><h2>Mail server</h2><p>${says}</p>${configured(doc, ['MAIL_SERVER', 'MAIL_FROM', 'MAIL_TO'])}
    <div class="do">${button('test-mail', 'Send a test email', { off: !ready })}<span class="told" role="status"></span></div></section>`;
}

// Like the mail server: the token is in the app's configuration and never comes here.
function hardcoverPart(doc) {
  if (!doc.you.admin || !doc.readers.length || !doc.hardcover) return '';
  const h = doc.hardcover, gives = 'suggestions under “You might like”, more synopses, and genres Amazon does not give';
  return `<section class="card"><h2>Suggestions and Hardcover</h2>${h.set
    ? `<p>A Hardcover token is set. It gives ${gives}.</p><p class="dim">${h.at ? `Last asked ${day(h.at)}, and again with every weekly sync.` : 'It is asked for the first time with the next weekly sync.'}</p>${configured(doc, ['HARDCOVER_TOKEN'])}`
    : `<p>No token is set, so there are no suggestions. With a free account at Hardcover you get ${gives}.</p><ol><li>Make an account at <a href="https://hardcover.app" target="_blank" rel="noopener">hardcover.app</a>.</li><li>Copy the token from <a href="https://hardcover.app/account/api" target="_blank" rel="noopener">hardcover.app/account/api</a>.</li>
      ${doc.proxied ? '<li>Set it as <code>HARDCOVER_TOKEN</code> for the container.</li><li>Start the container again. ' : '<li>In Home Assistant, open Settings, Apps, Kindle household, Configuration, and paste it at <b>Hardcover token</b>.</li><li>Restart the app. '}The first suggestions come with the next weekly sync.</li></ol>`}</section>`;
}

// Pages this app has no part in: they open for whoever is signed in at Amazon in this browser.
const AMAZON = [['Books', 'hz/mycd/digital-console/contentlist/allcontent/dateDsc', 'everything in the account: send to a Kindle, return, delete'], ['Collections', 'hz/mycd/digital-console/contentlist/collection/modDateDsc/', 'rename or delete one'],
  ['Devices', 'hz/mycd/digital-console/alldevices', 'names of Kindles and phones, and the connection of this app'], ['Kindle Unlimited', 'kindle-dbs/ku/ku-central', 'what is borrowed, and the membership'],
  ['Amazon Family', 'myh/manage', 'who shares books with whom, once called Household'], ['Members', 'hz/profilepicker/amazonfamily/members', 'everybody in the family, with and without an account'], ['Enter a code', 'code', 'to connect an account here']];
const amazonPart = doc => !doc.readers.length ? '' : `<section class="card"><h2>Pages at Amazon</h2><p class="dim">For what this app does not do. They show the account that is signed in at Amazon in this browser.</p>
  <ul class="pages">${AMAZON.map(([name, path, what]) => `<li><a href="https://www.amazon.com/${path}" target="_blank" rel="noopener">${name}</a> <span class="dim">· ${what}</span></li>`).join('')}</ul></section>`;

// Asked before a file takes the place of everything. '' while there is nothing here to lose.
const leaveQuestion = r => `<p><b>Remove ${esc(r.name)}?</b> Their shelf is empty, so no marks are lost. Their settings here go, and a Kindle that was theirs is nobody’s again.</p>
    <div class="do">${button('stay', 'Keep', { of: r.id })}${button('left', 'Remove', { kind: ' danger', of: r.id })}</div>`;
function replaceQuestion(doc, file) {
  if (!doc.readers.length) return '';
  return `<p><b>Replace everything ${doc.readers.map(r => esc(r.name)).join(' and ')} marked here</b> with what is in ${esc(file)}? What is here now is kept, and can be put back under “Put an earlier one back”.</p>
    <div class="do">${button('keep', 'Keep what is here')}${button('replace', 'Replace everything', { kind: ' danger' })}</div>`;
}
const copiesPart = copies => !copies || !copies.length ? '' : `<details class="card"><summary>Put an earlier one back</summary><p class="dim">What was here before something else was brought in. It takes the place of what is here now, which is kept in turn. With other readers than now, Amazon accounts have to be connected again.</p>
  <ul class="pages">${copies.map(c => `<li>Replaced ${day(c.at)} ${button('restore', 'Put back', { of: c.name })}</li>`).join('')}</ul><span class="told" role="status"></span></details>`;

// {name of the part of the page: its html}, '' for one that is not shown.
function settingsParts(doc, now) {
  const me = doc.readers.find(r => r.you), admin = doc.you.admin, m = doc.mail;
  const trouble = [...(doc.trouble || []), ...(doc.last_sync && doc.last_sync.ok === false ? [`The last weekly sync failed: ${doc.last_sync.error}`] : [])];
  const toShelf = '<div class="do"><a class="btn go" href="./">Open my shelf</a></div>';
  return {
    intro: !doc.readers.length ? (admin ? '<p>Connect the Amazon account that has the library, or bring your data from another installation (below).</p>' : '<p>Nothing is set up yet. Ask an administrator to open this page.</p>')
      : !me ? `<p><b>Hello ${esc(doc.you.name)}.</b> Your login is not linked to a shelf. ${admin ? 'Choose it at your name below' : 'Ask an administrator to choose it here'}, and your own shelf opens from then on.</p>`
      : !doc.library && !doc.readers[0].account && !admin && !doc.readers[0].you ? `<p>Your shelf waits until ${esc(doc.readers[0].name)} has connected the Amazon account that has the library.</p>`
      : !doc.library && !doc.readers[0].account ? `<p>Connect the Amazon account of ${esc(doc.readers[0].name)}, or bring your data from another installation (below).</p>`
      : !doc.sync.first || doc.sync.state === 'done' || doc.sync.state === 'idle' || doc.sync.why === 'signin' ? ''
      : doc.sync.state === 'failed' ? `<p>The library could not be read to the end. Open the shelf and press “Try again” there.</p>${toShelf}`
      : `<p role="status"><b>The library is being read for the first time.</b> The shelves are open already and fill in by themselves. That can take an hour, and goes on when you leave this page.</p>${toShelf}`,
    trouble: trouble.map(t => `<p class="bad">${esc(t)}</p>`).join(''),
    readers: doc.readers.map(r => readerCard(r, doc, now)).join('') + addForm(doc),
    accounts: accountsPart(doc), devices: devicesPart(doc), times: timesPart(doc),
    emails: !me ? '' : `<form class="card" data-form="emails"><h2>Your emails</h2><label class="check"><input type="checkbox" name="alerts"${me.alerts ? ' checked' : ''}> Email me the morning a pre-ordered next book comes out</label>
      ${field('email', 'Your email address', me.email, 'type="email" autocomplete="email"')}${m.host || !admin ? '' : '<p class="dim">Nothing is sent until a mail server is set (below).</p>'}${save()}</form>`,
    collections: !admin || !doc.readers.length ? '' : `<section class="card"><h2>Kindle collections</h2><label class="check"><input type="checkbox" data-switch="collections"${doc.collections ? ' checked' : ''}> Keep a collection for each reader on the Kindles</label>
      <p class="dim">Books go into “${esc(doc.readers[0].name)}”, “${esc(doc.readers[0].name)} paused” and so on, as they are marked here. ${doc.shared ? 'Every Kindle on the account shows all of them.' : 'A Kindle shows only what its own Amazon account has, so every connected account gets all of them.'}${!doc.shared && doc.readers.some(r => !r.account) ? ` Not connected yet: ${doc.readers.filter(r => !r.account).map(r => esc(r.name)).join(' and ')}.` : ''} Collections you made yourself are left alone.</p><span class="told" role="status"></span></section>`,
    hardcover: hardcoverPart(doc), amazon: amazonPart(doc), mail: mailPart(doc),
    more: !admin ? '' : `<details class="card"${!doc.readers.length ? ' open' : ''}><summary>Bring data from another installation</summary><form data-form="database"><p class="dim">Choose its file <b>shelves.db</b>. It replaces the marks and shelves here; what is here now is kept and can be put back. Accounts are connected again with a code. Stop the other installation first, or both send emails and change the Kindle collections.</p>
      <div class="line"><label for="f-file">Database file</label><input id="f-file" name="file" type="file" accept=".db" required></div>${doc.importing ? '<p role="status">Waiting for its turn…</p>' : doc.imported ? `<p class="dim">Last brought in ${day(doc.imported.at)}: ${doc.imported.marks} marks.</p>` : ''}${save('Upload and replace')}<div class="sure" role="alert"></div></form></details>${copiesPart(doc.copies)}
      ${doc.integration ? `<details class="card"><summary>${doc.proxied ? 'Connect Home Assistant (optional)' : 'Home Assistant integration by hand'}</summary><p class="dim">${doc.proxied ? 'For its sensors and alerts. Publish the port below, install the integration in Home Assistant and enter this:' : 'Home Assistant finds the app by itself once the integration is installed. Only when it does not, enter this:'}</p><dl><dt>Host</dt><dd>${doc.proxied ? 'the address of the computer the container is on' : `<code>${esc(doc.integration.host)}</code>`}</dd><dt>Port</dt><dd><code>${doc.integration.port}</code></dd><dt>Key</dt><dd><code class="key" hidden>${esc(doc.integration.key)}</code>${button('show-key', 'Show')}</dd></dl></details>` : ''}`,
  };
}
// Whether something is going on that the page has to keep looking at.
const mustLook = doc => !!(doc.importing || doc.connect && GOING.includes(doc.connect.state) || doc.sync.state === 'running');
if (typeof module !== 'undefined') module.exports = { connectPanel, leaveQuestion, replaceQuestion, settingsParts, mustLook };
