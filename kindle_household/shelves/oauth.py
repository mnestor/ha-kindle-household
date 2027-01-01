"""The sign-in of an assistant to the standalone container: OAuth 2.1 with PKCE, as the Model Context Protocol asks.

In Home Assistant, Home Assistant signs the assistant in (the integration's assistant.py); this is for the container
behind a proxy (standalone.py). The proxy signs people in, and only /oauth/authorize is behind it: there a reader says
yes, as whoever the proxy says they are. Everything else an assistant reaches without the proxy's login, so the proxy
has to let these through: /mcp, /oauth/token, /oauth/register and /.well-known/.

An assistant is known by the address of its own description (a client ID metadata document, as Claude uses), or
registers itself (RFC 7591). A code lives a minute; an access token an hour; a refresh token 30 days and once.
Only hashes of them are kept.
"""
import base64, hashlib, html, json, re, secrets, time, urllib.parse
from . import db

CODE, ACCESS, REFRESH = 60, 3600, 30 * 86400   # seconds
URL = re.compile(r'^https://[^/\s?#]+(/[^\s#]*)?\Z')
LOCAL = re.compile(r'^http://(localhost|127\.0\.0\.1|\[::1\])(:\d+)?(/[^\s#]*)?\Z')   # an assistant on the computer itself

class Wrong(Exception):
    """An OAuth error: (code, text), as RFC 6749 names them."""
    def __init__(self, code, text): super().__init__(text); self.code = code

def _hash(secret): return hashlib.sha256(secret.encode()).hexdigest()
def _now(): return int(time.time())

# --- what the assistant reads first ---
def resource(public):
    return {'resource': public.rstrip('/') + '/mcp', 'authorization_servers': [public.rstrip('/')], 'bearer_methods_supported': ['header']}

def server(public):
    base = public.rstrip('/')
    return {'issuer': base, 'authorization_endpoint': base + '/oauth/authorize', 'token_endpoint': base + '/oauth/token', 'registration_endpoint': base + '/oauth/register',
            'response_types_supported': ['code'], 'grant_types_supported': ['authorization_code', 'refresh_token'], 'code_challenge_methods_supported': ['S256'],
            'token_endpoint_auth_methods_supported': ['none'], 'client_id_metadata_document_supported': True}

# --- who the assistant is ---
def register(data, doc):
    """RFC 7591, for a public client: which addresses it may be sent back to."""
    uris = doc.get('redirect_uris')
    if not isinstance(uris, list) or not uris or len(uris) > 10 or not all(isinstance(u, str) and (URL.match(u) or LOCAL.match(u)) for u in uris):
        raise Wrong('invalid_redirect_uri', 'redirect_uris: https addresses, or http on localhost')
    name = doc.get('client_name') if isinstance(doc.get('client_name'), str) else ''
    id = 'c-' + secrets.token_urlsafe(16)
    db.put(data, 'oauth_clients', {id: {'uris': uris, 'name': name[:100], 'at': _now()}})
    return {'client_id': id, 'client_id_issued_at': _now(), 'redirect_uris': uris, 'token_endpoint_auth_method': 'none', 'grant_types': ['authorization_code', 'refresh_token'], 'response_types': ['code'],
            **({'client_name': name[:100]} if name else {})}

def client(data, id, redirect):
    """The name to show for that assistant, if it may be sent back to `redirect`."""
    if not isinstance(id, str) or not isinstance(redirect, str): raise Wrong('invalid_request', 'client_id and redirect_uri')
    known = db.table(data, 'oauth_clients').get(id)
    if known:
        if redirect not in known['uris']: raise Wrong('invalid_request', 'redirect_uri is not one this assistant registered')
        return known['name'] or urllib.parse.urlsplit(redirect).hostname
    # A client ID that is an address: it may only be sent back to the same site, as IndieAuth and Home Assistant have it.
    if URL.match(id) and URL.match(redirect) and urllib.parse.urlsplit(id).netloc == urllib.parse.urlsplit(redirect).netloc: return urllib.parse.urlsplit(id).hostname
    raise Wrong('invalid_request', 'unknown client_id, or redirect_uri not on its site')

# --- the reader says yes ---
def asked(data, query):
    """What /oauth/authorize was asked, checked: {client, redirect, state, challenge, name}."""
    one = lambda k: (query.get(k) or [None])[0]
    name = client(data, one('client_id'), one('redirect_uri'))   # before anything is sent to redirect_uri
    if one('response_type') != 'code': raise Wrong('unsupported_response_type', 'response_type: code')
    if one('code_challenge_method') != 'S256' or not re.fullmatch(r'[A-Za-z0-9_-]{43}', one('code_challenge') or ''): raise Wrong('invalid_request', 'code_challenge with S256')
    return {'client': one('client_id'), 'redirect': one('redirect_uri'), 'state': one('state'), 'challenge': one('code_challenge'), 'name': name}

def page(ask, person_name):
    """The question, with a form that comes back here: no script, and nothing of the assistant's but its name."""
    hidden = ''.join(f'<input type="hidden" name="{k}" value="{html.escape(v or "", quote=True)}">' for k, v in ask.items() if k != 'name')
    return f'''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Let an assistant in?</title>
<style>body{{font:16px/1.5 system-ui,sans-serif;max-width:32rem;margin:10vh auto;padding:0 20px;color:#18201d}}button{{font:inherit;min-height:44px;padding:0 18px;border-radius:10px;border:1px solid #9aa8a2;background:#fff;margin-right:8px}}button[value=yes]{{background:#0f6e61;color:#fff;border-color:#0f6e61}}</style>
<h1>Let {html.escape(ask["name"])} in?</h1>
<p>It can read the household’s books and what <b>{html.escape(person_name)}</b> marked, and add or take off printed books. It cannot change anything else.</p>
<form method="post">{hidden}<button name="answer" value="yes">Let it in</button><button name="answer" value="no">No</button></form></html>'''

def answered(data, form, person):
    """Where the browser goes now: back to the assistant, with a code, or with a no."""
    ask = asked(data, form)
    back = lambda **q: ask['redirect'] + ('&' if '?' in ask['redirect'] else '?') + urllib.parse.urlencode({**q, **({'state': ask['state']} if ask['state'] else {})})
    if (form.get('answer') or [None])[0] != 'yes': return back(error='access_denied')
    code = secrets.token_urlsafe(32)
    db.put(data, 'oauth_tokens', {_hash(code): {'kind': 'code', 'person': person, 'client': ask['client'], 'redirect': ask['redirect'], 'challenge': ask['challenge'], 'until': _now() + CODE}})
    return back(code=code)

# --- tokens ---
def _take(data, secret, kind):
    """A code or refresh token, once: it is gone after this."""
    key = _hash(secret) if isinstance(secret, str) else None
    found = key and db.table(data, 'oauth_tokens').get(key)
    if key and found: db.drop(data, 'oauth_tokens', [key])
    if not found or found['kind'] != kind or found['until'] < _now(): raise Wrong('invalid_grant', 'expired, used, or never given')
    return found

def _give(data, person, client):
    access, refresh = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
    db.put(data, 'oauth_tokens', {_hash(access): {'kind': 'access', 'person': person, 'client': client, 'until': _now() + ACCESS},
                                  _hash(refresh): {'kind': 'refresh', 'person': person, 'client': client, 'until': _now() + REFRESH}})
    _tidy(data)
    return {'access_token': access, 'token_type': 'Bearer', 'expires_in': ACCESS, 'refresh_token': refresh}

def _tidy(data):
    gone = [k for k, v in db.table(data, 'oauth_tokens').items() if v['until'] < _now()]
    if gone: db.drop(data, 'oauth_tokens', gone)

def token(data, form):
    """/oauth/token: a code for tokens, or a refresh token for new ones."""
    one = lambda k: (form.get(k) or [None])[0]
    grant = one('grant_type')
    if grant == 'authorization_code':
        verifier = one('code_verifier') or ''
        if not re.fullmatch(r'[A-Za-z0-9._~-]{43,128}', verifier): raise Wrong('invalid_request', 'code_verifier')
        found = _take(data, one('code'), 'code')
        if found['client'] != one('client_id') or found['redirect'] != one('redirect_uri'): raise Wrong('invalid_grant', 'not the client or redirect_uri the code was given to')
        if base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b'=').decode() != found['challenge']: raise Wrong('invalid_grant', 'code_verifier does not fit')
        return _give(data, found['person'], found['client'])
    if grant == 'refresh_token':
        found = _take(data, one('refresh_token'), 'refresh')
        if one('client_id') and one('client_id') != found['client']: raise Wrong('invalid_grant', 'not the client it was given to')
        return _give(data, found['person'], found['client'])
    raise Wrong('unsupported_grant_type', 'authorization_code or refresh_token')

def person_of(data, header):
    """The reader an access token was given for, or None."""
    scheme, _, secret = (header or '').partition(' ')
    if scheme.lower() != 'bearer' or not secret: return None
    found = db.table(data, 'oauth_tokens').get(_hash(secret.strip()))
    return found['person'] if found and found['kind'] == 'access' and found['until'] >= _now() else None

def error(e): return {'error': e.code, 'error_description': str(e)}
def form(body): return urllib.parse.parse_qs(body.decode('utf-8', 'replace'), keep_blank_values=True)
def as_json(doc): return json.dumps(doc)
