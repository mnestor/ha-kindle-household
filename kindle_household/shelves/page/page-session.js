// The session Home Assistant gives a page in a frame. It ends after a while without use, such as when a phone sleeps,
// and from then on Home Assistant refuses every request with a 401, before it gets to this app.
// Home Assistant renews it only now and then, so somebody who picks the phone up is faster. pages.py puts this file into
// the page; tests/page-session.test.js runs it in node.
async function newSession(win) {
  if (win.parent === win) throw new Error('not in Home Assistant');
  const { hass } = win.parent.document.querySelector('home-assistant');
  const slug = win.parent.location.pathname.split('/').find(p => p.endsWith('_kindle_household'));
  let got;
  try { got = await hass.callWS({ type: 'supervisor/ingress/session', slug }); }
  catch (e) { got = await hass.callWS({ type: 'supervisor/api', endpoint: '/ingress/session', method: 'post' }); }   // before that command existed
  win.document.cookie = `ingress_session=${got.session};path=/api/hassio_ingress/;SameSite=Strict${win.location.protocol === 'https:' ? ';Secure' : ''}`;
}

// fetch() that gets over an ended session. ask.lost: it did not, so only loading everything again helps.
function createAsk({ renew, fetch = (...a) => globalThis.fetch(...a), wait = ms => new Promise(r => setTimeout(r, ms)) }) {
  let renewing = null;
  const slow = () => new Promise((_, no) => { const t = setTimeout(() => no(new Error('no answer')), 5000); if (t.unref) t.unref(); });   // one asked for while the connection is away may never be answered
  const renewed = () => renewing ||= Promise.race([renew(), slow()]).finally(() => { renewing = null; });
  async function ask(url, how) {
    let r = await fetch(url, how);
    for (const pause of [0, 1000, 3000]) {
      if (r.status !== 401) break;
      if (pause) await wait(pause);
      try { await renewed(); } catch (e) { continue; }
      r = await fetch(url, how);   // safe to repeat: the first one never arrived
    }
    ask.lost = r.status === 401;
    return r;
  }
  return ask;
}

function syncBar({ unsent, lost }) {
  return { text: unsent ? 'Not saved yet: only on this device.' : 'No connection to Home Assistant.', button: lost ? 'Reload' : 'Try again' };
}
function drawSync(bar, state) {
  const { text, button } = syncBar(state), said = bar.querySelector('span');
  if (said.textContent !== text) said.textContent = text;   // the same again would be read out every time
  bar.querySelector('button').textContent = button;
}
if (typeof module !== 'undefined') module.exports = { newSession, createAsk, syncBar };
