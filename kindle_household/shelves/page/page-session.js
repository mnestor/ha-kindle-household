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

// fetch() that gets over an ended session. ask.lost: it did not, so only loading everything again helps. renew: null behind a
// proxy that signs people in, which answers an ended login with a 401, by sending the browser elsewhere, or with a page to log in.
function createAsk({ renew, fetch = (...a) => globalThis.fetch(...a), wait = ms => new Promise(r => setTimeout(r, ms)) }) {
  let renewing = null;
  const slow = () => new Promise((_, no) => { const t = setTimeout(() => no(new Error('no answer')), 5000); if (t.unref) t.unref(); });   // one asked for while the connection is away may never be answered
  const renewed = () => renewing ||= Promise.race([renew(), slow()]).finally(() => { renewing = null; });
  async function ask(url, how) {
    if (!renew) {
      ask.lost = false;
      const r = await fetch(url, { ...how, redirect: 'manual' });   // followed, it would look like a connection that is away
      ask.lost = r.status === 401 || r.type === 'opaqueredirect' || /html/.test(r.headers.get('content-type') || '');
      return r;
    }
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

// unsent: there are changes to save. answered: something did answer, only not the way it should. trying, again: somebody
// pressed the button, and it did not help.
function syncBar({ unsent, lost, answered, trying, again, proxied }) {
  const why = lost ? proxied ? 'Your login has ended' : 'Home Assistant ended the session of this page' : answered ? 'The app did not take it' : `${!unsent && again ? 'Still no' : 'No'} connection to ${proxied ? 'the app' : 'Home Assistant'}`;
  const text = unsent ? `${again ? 'Still not saved' : 'Not saved yet'}. ${why}. Your changes are kept on this device.` : `${why}.`;
  return { text, busy: !!trying, button: trying ? 'Trying…' : lost ? 'Reload' : 'Try again' };
}
function drawSync(bar, state) {
  const { text, button, busy } = syncBar(state), said = bar.querySelector('span'), press = bar.querySelector('button');
  if (said.textContent !== text) said.textContent = text;   // the same again would be read out every time
  press.textContent = button; press.setAttribute('aria-disabled', String(busy));   // disabled would lose the focus
}
if (typeof module !== 'undefined') module.exports = { newSession, createAsk, syncBar };
