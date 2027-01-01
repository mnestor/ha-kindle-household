"""The pages and their API. Home Assistant is in front, or a proxy (standalone.py): it signs people in and says who they are.

  GET    /                     the shelf of whoever is asking; ?shelf=<reader> another one
  GET    /settings             the Settings page
  GET    /api/state/<reader>   -> {"overrides": {...}, "updatedAt": "..."}
  PATCH  /api/state/<reader>   <- {"changes": {series: {field: value or null}}} -> the new state; anything left out stays
  GET    /api/page/<reader>    -> the data of that page, after the pages were made again
  GET    /api/elsewhere/<reader>  -> what only somebody else reads
  GET    /api/kindle           -> how the Kindle collections and the search for new books are doing (marks.kindle)
  PATCH  /api/kindle           <- {"want": "books"}   get new books now; 429 right after the last time
  PATCH  /api/kindle           <- {"return": asin, "sure": bool}   give a borrowed book back; 409 while another one is going
  GET    /api/settings, PATCH /api/settings   see settings.py
  POST   /api/database         a database file to put in the place of this one
  GET    /api/physical         -> the printed books, and the last search (physical.py)
  POST   /api/physical         <- {"find": words} | {"add": Hardcover id} | {"remove": Hardcover id}
  GET    /health

Everything but /health only from Home Assistant's ingress or that proxy. The integration has a port of its own, with a key.
This process cannot read the Amazon sign-ins; what needs them is asked of app.py through files in DIR/marks.
"""
import hmac, json, os, re, socket, threading, time, urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from . import counts, db, marks, mcp, oauth, pages, physical, progress, settings, standalone, upload

PORT, INTEGRATION_PORT = 8099, 8098
INGRESS = '172.30.32.2'   # the address Home Assistant's ingress always comes from
MAX_BYTES, MAX_DATABASE = 512 * 1024, 15 * 1024 * 1024   # ingress takes 16 MB at most
AGAIN = 120   # seconds between two searches for new books: each is a few dozen requests to Amazon
ASIN = re.compile(r'^[A-Z0-9]{10}\Z')

class Refused(Exception):
    def __init__(self, code, message): super().__init__(message); self.code = code

def new_books(data):
    now = marks.kindle(data)
    if now['what'] != 'books' or now['state'] not in ('waiting', 'running'):
        if time.time() - now['books_at'] < AGAIN: raise Refused(429, 'just looked for new books; try again in two minutes')
        marks.ask(data, marks.BOOKS)
    return marks.kindle(data)

class Base(BaseHTTPRequestHandler):
    server_version, sys_version = 'shelves', ''
    data = None   # set by serve()
    timeout = 60   # seconds without a byte from the other side

    def reply(self, code, body, kind='application/json', headers=None):
        body = body.encode() if isinstance(body, str) else json.dumps(body, ensure_ascii=False).encode()
        headers = headers or {}
        self.send_response(code)
        for name, value in (('Content-Type', kind), ('Content-Length', str(len(body))), ('Cache-Control', 'no-store'), ('X-Content-Type-Options', 'nosniff'), *([('Content-Security-Policy', pages.policy())] if kind.startswith('text/html') and 'Content-Security-Policy' not in headers else []), *headers.items()): self.send_header(name, value)
        self.end_headers()
        self.wfile.write(body)

    def answer(self, work):
        try: self.reply(*work())
        except Refused as e: self.reply(e.code, {'error': str(e)})
        except settings.NotAllowed as e: self.reply(403, {'error': str(e)})
        except ValueError as e: self.reply(400, {'error': str(e)})
        except Exception:
            self.reply(500, {'error': 'Something went wrong. The log of the app says more.'}); raise

    def raw(self, most=MAX_BYTES):
        try:
            if (self.headers.get('Transfer-Encoding') or '').lower() == 'chunked': return self.pieces(most)
            n = int(self.headers.get('Content-Length') or 0); self.fits(n, most)
            return self.rfile.read(n)
        except TimeoutError: self.close_connection = True; raise Refused(408, 'The rest did not arrive. Try again.')

    def fits(self, n, most):
        if 0 < n <= most: return
        self.close_connection = True   # what was not read would be taken for the next request
        raise Refused(413, f'This is too big: {most // 1024 // 1024} MB is the most.' if n > MAX_BYTES else 'Nothing arrived, or too much.')

    def pieces(self, most):
        """Home Assistant passes an upload on without its length (ingress_stream), which http.server leaves to us."""
        out, size = bytearray(), 0
        while n := int(self.rfile.readline(100).split(b';')[0], 16):
            if not 0 < n <= MAX_DATABASE: self.close_connection = True; raise ValueError('chunk')
            piece = self.rfile.read(n); size += n
            if len(piece) < n or self.rfile.readline(3) != b'\r\n': self.close_connection = True; raise ValueError('The upload was cut off. Try again.')
            if size <= most: out += piece   # the rest is read and dropped: an answer before the end would not arrive
            elif size > 2 * MAX_DATABASE: self.fits(size, most)   # but not without end
        while self.rfile.readline(1000).strip(): pass   # trailers
        self.fits(size, most)
        return bytes(out)

    def body(self):
        doc = json.loads(self.raw())
        if not isinstance(doc, dict): raise ValueError('expected an object')
        return doc

    def assistant(self, person):
        """One message of the Model Context Protocol (mcp.py), from whoever signed in as `person`."""
        if not person: raise Refused(403, 'Nobody’s shelf belongs to this login. Choose one in the app’s Settings.')
        message = json.loads(self.raw())
        if isinstance(message, list): raise ValueError('one message at a time')
        out = mcp.answer(self.data, person, message)
        return (202, '', 'text/plain') if out is None else (200, out)

    def do_GET(self): self.answer(lambda: self.route('GET'))
    def do_PATCH(self): self.answer(lambda: self.route('PATCH'))
    def do_POST(self): self.answer(lambda: self.route('POST'))

    def log_message(self, fmt, *args):
        # Refusals only: the address holds nothing secret, but every row somebody opens is nobody's business.
        if len(args) > 1 and str(args[1]) >= '400': super().log_message(fmt, *args)

# The standalone container's sign-in for an assistant (oauth.py). All but /oauth/authorize without the proxy's login.
OAUTH = {('GET', '/.well-known/oauth-protected-resource'): 'oauth_resource', ('GET', '/.well-known/oauth-protected-resource/mcp'): 'oauth_resource',
         ('GET', '/.well-known/oauth-authorization-server'): 'oauth_server', ('POST', '/oauth/register'): 'oauth_register', ('POST', '/oauth/token'): 'oauth_token',
         ('GET', '/oauth/authorize'): 'oauth_ask', ('POST', '/oauth/authorize'): 'oauth_answer', ('POST', '/mcp'): 'oauth_mcp'}

def _oauth(work):
    """An OAuth endpoint: its errors in OAuth's words."""
    def run(self, url):
        try: return work(self, url)
        except oauth.Wrong as e: return 400, oauth.error(e)
    return run

class Standalone:
    """What Pages does for an assistant when there is no Home Assistant."""
    def oauth_resource(self, url): return 200, oauth.resource(self.proxy.url)
    def oauth_server(self, url): return 200, oauth.server(self.proxy.url)

    @_oauth
    def oauth_register(self, url): return 201, oauth.register(self.data, self.body())

    @_oauth
    def oauth_token(self, url): return 200, oauth.token(self.data, oauth.form(self.raw()))

    def oauth_signed_in(self):
        viewer = self.viewer()
        person = self.own(viewer)
        if not person: raise Refused(403, 'No shelf belongs to you yet. Choose one in Settings first.')
        return person

    @_oauth
    def oauth_ask(self, url):
        ask = oauth.asked(self.data, urllib.parse.parse_qs(url.query))
        person = self.oauth_signed_in()
        name = next(p['name'] for p in marks.people(self.data) if p['id'] == person)
        back = urllib.parse.urlsplit(ask['redirect'])
        return 200, oauth.page(ask, name), 'text/html; charset=utf-8', {
            'Content-Security-Policy': f"default-src 'none'; style-src 'unsafe-inline'; form-action 'self' {back.scheme}://{back.netloc}; frame-ancestors 'none'; base-uri 'none'"}

    @_oauth
    def oauth_answer(self, url):
        person = self.oauth_signed_in()   # and the form came from PUBLIC_URL: the proxy login checks Origin
        return 302, '', 'text/plain', {'Location': oauth.answered(self.data, oauth.form(self.raw()), person)}

    def oauth_mcp(self, url):
        person = oauth.person_of(self.data, self.headers.get('Authorization'))
        if not person:
            return 401, {'error': 'Sign in first.'}, 'application/json', {'WWW-Authenticate': f'Bearer resource_metadata="{self.proxy.url.rstrip("/")}/.well-known/oauth-protected-resource"'}
        return self.assistant(person)

class Pages(Standalone, Base):
    ingress, integration, proxy = INGRESS, None, None   # proxy: a standalone.Proxy, when it runs without Home Assistant

    def viewer(self):
        """Who is asking, as whoever signed them in says. Remembered by name, so Settings can offer them."""
        id, name, admin = (self.from_proxy if self.proxy else self.from_home_assistant)()
        if db.table(self.data, 'users').get(id) != name: db.put(self.data, 'users', {id: name})
        return {'id': id, 'name': name, 'admin': admin}

    def from_home_assistant(self):
        if self.client_address[0] != self.ingress: raise Refused(403, 'Open it in Home Assistant.')
        id = self.headers.get('X-Remote-User-Id')
        if not id: raise Refused(403, 'Home Assistant did not say who you are. Update Home Assistant, then open the app again.')
        name = self.headers.get('X-Remote-User-Display-Name') or self.headers.get('X-Remote-User-Name') or 'Somebody'
        return id, standalone.utf8(name), 'system-admin' in (self.headers.get('X-Remote-User-Groups') or '').split(',')

    def from_proxy(self):
        if not self.proxy.trusts(self.client_address[0]): raise Refused(403, f'Open it at {self.proxy.url}. If you did, TRUSTED_PROXY does not name the proxy this came from; the log has its address.')
        try: who = self.proxy.viewer(self.headers)
        except standalone.Unclear as e: raise Refused(403, str(e)) from None
        if not who: raise Refused(403, f'The proxy did not say who you are. It has to send {self.proxy.headers[0]}.')
        if self.command != 'GET' and not self.proxy.allows(self.headers.get('Origin')): raise Refused(403, f'Changes are only taken from {self.proxy.url}.')
        return who

    def reader(self, id):
        if id not in marks.ids(self.data): raise Refused(404, 'not found')
        return id

    def route(self, method):
        url = urllib.parse.urlsplit(self.path); parts = url.path.strip('/').split('/')
        if url.path == '/health': return 200, {'ok': True}
        if self.proxy and (method, url.path) in OAUTH: return getattr(self, OAUTH[method, url.path])(url)
        viewer = self.viewer()
        work = {('GET', ''): lambda: self.shelf(viewer, urllib.parse.parse_qs(url.query).get('shelf', [None])[0]), ('GET', 'settings'): lambda: self.settings_page(viewer),
                ('GET', 'api/kindle'): self.going_on, ('PATCH', 'api/kindle'): self.kindle,
                ('GET', 'api/settings'): lambda: settings.show(self.data, viewer, self.integration), ('PATCH', 'api/settings'): lambda: self.change_settings(viewer),
                ('POST', 'api/database'): lambda: self.database(viewer),
                ('GET', 'api/physical'): lambda: physical.shown(self.data), ('POST', 'api/physical'): lambda: self.printed(viewer),
                ('GET', 'api/state'): lambda: self.marked(marks.state(self.data, self.reader(parts[2]))), ('PATCH', 'api/state'): lambda: self.mark(viewer, self.reader(parts[2])),
                ('GET', 'api/page'): lambda: self.made('pages', self.reader(parts[2])), ('GET', 'api/elsewhere'): lambda: self.made('elsewhere', self.reader(parts[2]))}
        of_one = parts[:2] in (['api', 'state'], ['api', 'page'], ['api', 'elsewhere'])
        does = work.get((method, '/'.join(parts[:2]))) if len(parts) == (3 if of_one else len(parts[:2])) else None
        if not does: raise Refused(404, 'not found')
        out = does()
        return (200, out, 'text/html; charset=utf-8') if isinstance(out, str) else (200, out)

    def going_on(self): return {**marks.kindle(self.data), 'sync': progress.show(self.data)}

    def made(self, table, person): return db.table(self.data, table).get(person) or {'series': [], 'standalone': []}

    def own(self, viewer): return next((p['id'] for p in marks.people(self.data) if p['user'] == viewer['id']), None)

    def shelf(self, viewer, asked):
        own = self.own(viewer)
        person = self.reader(asked) if asked else own
        page = person and pages.shelf_page(self.data, person, own)
        return page or self.settings_page(viewer)   # which says what is missing first

    def settings_page(self, viewer): return pages.fill('settings', 'Settings', doc=settings.show(self.data, viewer, self.integration))

    def mark(self, viewer, person):
        doc = self.body()
        if person != self.own(viewer): raise Refused(403, 'Everybody changes their own shelf only.')
        if set(doc) - {'changes'}: raise ValueError('changes')
        return self.marked(marks.change(self.data, person, doc.get('changes', {}), themselves=True))

    def marked(self, state): return {k: state[k] for k in ('overrides', 'updatedAt')}   # not the settings: an email address is for Settings

    def kindle(self):
        doc = self.body()
        if doc == {'want': 'books'}: new_books(self.data); return self.going_on()
        if doc == {'want': 'library'}: progress.again(self.data); return self.going_on()
        asin, sure = doc.pop('return', None), doc.pop('sure', False)
        if doc or not isinstance(asin, str) or not ASIN.match(asin) or not isinstance(sure, bool): raise ValueError('return: a book, or want: books or library')
        if marks.kindle(self.data)['returning']: raise Refused(409, 'one book at a time')
        marks.ask_return(self.data, asin, sure)
        return self.going_on()

    def printed(self, viewer):
        doc = self.body()
        if len(doc) != 1: raise ValueError('find, add or remove')
        if 'find' in doc: physical.ask_search(self.data, doc['find']); return physical.shown(self.data)
        if 'add' in doc: return physical.add(self.data, doc['add'], self.own(viewer))
        if 'remove' in doc: return physical.remove(self.data, doc['remove'])
        raise ValueError('find, add or remove')

    def change_settings(self, viewer):
        settings.change(self.data, self.body(), viewer)
        return settings.show(self.data, viewer, self.integration)

    def database(self, viewer):
        if not viewer['admin']: raise settings.NotAllowed(settings.CLOSED)
        return upload.take(self.data, self.raw(MAX_DATABASE))

class Integration(Base):
    key = None

    def route(self, method):
        if not hmac.compare_digest((self.headers.get('Authorization') or '').encode('latin-1', 'replace'), f'Bearer {self.key}'.encode()): raise Refused(401, 'wrong key')
        if (method, self.path) == ('GET', '/state'): return 200, counts.state(self.data)
        if (method, self.path) == ('POST', '/users'): return 200, settings.keep_users(self.data, self.body())
        if (method, self.path) == ('POST', '/new-books'): return 200, new_books(self.data)
        if (method, self.path) == ('POST', '/mcp'): return self.assistant(mcp.person_of(self.data, self.headers.get('X-Kindle-User')))
        raise Refused(404, 'not found')

def servers(data, key, host='0.0.0.0', port=PORT, integration_port=INTEGRATION_PORT, ingress=INGRESS):
    where = {'host': socket.gethostname(), 'port': integration_port, 'key': key}
    return [ThreadingHTTPServer((host, port), type('Pages', (Pages,), {'data': data, 'ingress': ingress, 'integration': where, 'proxy': standalone.Proxy() if standalone.on() else None})),
            ThreadingHTTPServer((host, integration_port), type('Integration', (Integration,), {'data': data, 'key': key}))]

def serve(data):
    marks.ids(data)   # now, so a database that cannot be opened stops the start instead of the first page
    page, integration = servers(data, os.environ['SHELVES_KEY'])
    threading.Thread(target=integration.serve_forever, daemon=True).start()
    page.serve_forever()
