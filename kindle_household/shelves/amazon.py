"""Every request to Amazon. None of it is an official interface: these are the requests of Amazon's own pages and of its
Kindle app, so any of them can stop working when Amazon changes something.

  * Your Books GraphQL   (library grouped by series, per-series book lists)
  * Manage Your Content  (read flags, devices, returned KU history, family-shared items, collections, returns)
  * series pages         (Amazon's book count + pre-orders with release dates)
  * book pages           (genre categories, page count; covers.py and synopsis.py read the rest)
  * the Kindle app's own service (where the reader is in a book)
"""
import base64, datetime, fcntl, html, http.cookiejar, json, os, re, subprocess, time, urllib.error, urllib.parse, urllib.request
from html import unescape as html_unescape
from pathlib import Path

BASE = 'https://www.amazon.com'
UA = 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/152.0.0.0 Safari/537.36'
SEL = 'NOT (222711ade9d0f22714af93d1c8afec60 OR 858f501de8e2d7ece33f768936463ac8) AND c7d317c25a9e6620490179542f086c61'
EXPERIMENT = base64.b64encode(json.dumps([{"experimentId": "ignorePSLD_f3beacefbe4b", "experimentKey": "ignorePSLD", "value": "true"}], separators=(',', ':')).encode()).decode()
PROD = 'product { asin title { displayString } byLine { contributors { name } } bindingInformation { binding { displayString } } bookSeries { singleBookView { series { title position numberOfBooks } } } }'
CHANGE_PAUSE = 1.2
PAUSE = 0.35  # seconds between page fetches — be a polite client

class NotSignedIn(Exception): pass

def log(*a):
    print(datetime.datetime.now().strftime('%H:%M:%S'), *a, flush=True)

# ---------------------------------------------------------------- HTTP session
def _retry(ask, tries, passing):
    """ask(), again after a pause when the connection failed or Amazon refused with a code that `passing` says goes over."""
    for n in range(1, tries + 1):
        try: return ask()
        except (urllib.error.URLError, TimeoutError) as e:   # an HTTPError is a URLError too
            if n == tries or isinstance(e, urllib.error.HTTPError) and not passing(e.code): raise
        time.sleep(5 * n)

def _find(d, key):
    """First value for `key` anywhere in a nested dict — device files from different registration tools nest
    the tokens differently (audible: top level; Kindle-style: tokens.bearer.refresh_token)."""
    if isinstance(d, dict):
        if key in d: return d[key]
        for v in d.values():
            r = _find(v, key)
            if r is not None: return r
    return None

def device_cookies(device_file, jar):
    """Puts a fresh amazon.com sign-in into `jar`, made from the refresh token of the registered Kindle app."""
    d = json.loads(Path(device_file).read_text())
    tok = _find(d, 'refresh_token')
    if not tok: raise NotSignedIn(f'{device_file} has no refresh_token')
    body = urllib.parse.urlencode({'app_name': d.get('app_name', 'Kindle'), 'app_version': d.get('app_version', '7.21'),
                                   'source_token': tok, 'source_token_type': 'refresh_token',
                                   'requested_token_type': 'auth_cookies', 'domain': '.amazon.com'}).encode()
    req = urllib.request.Request(BASE + '/ap/exchangetoken/cookies', data=body, method='POST',
                                 headers={'Content-Type': 'application/x-www-form-urlencoded', 'User-Agent': UA,
                                          'x-amzn-identity-auth-domain': 'api.amazon.com'})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code in (400, 401, 403): raise NotSignedIn(f'device token rejected (HTTP {e.code})')
        raise
    got = (((resp.get('response') or {}).get('tokens') or {}).get('cookies') or {}).get('.amazon.com') or []
    if not any(c.get('Name') == 'at-main' for c in got):
        raise NotSignedIn('device token exchange returned no sign-in cookies')
    for c in got:
        v = c['Value'].strip('"')   # verified 2026-10-18: Amazon accepts the unquoted values
        exp = http.cookiejar.http2time(c['Expires']) if c.get('Expires') else None   # never 0 — the jar would treat it as expired
        jar.set_cookie(http.cookiejar.Cookie(0, c['Name'], v, None, False, '.amazon.com', True, True, c.get('Path') or '/', True,
                                             bool(c.get('Secure')), exp, exp is None, None, None, {'HttpOnly': None} if c.get('HttpOnly') else {}))
    return len(got)

class Session:
    """Signed in with the Kindle app connected as the first reader's: DIR/device.json (connect.py). Every process gets a
    web session of its own from it, kept in memory. One at a time per account, so two runs do not change it at once.
    device_file: another reader's."""
    def __init__(self, data, device_file=None):
        device_file = device_file or Path(data) / 'device.json'
        if not device_file.exists(): raise NotSignedIn('no Amazon account is connected')
        self._lock = open(device_file.with_suffix('.lock'), 'a')
        try:
            fcntl.flock(self._lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            log('another run is signed in — waiting')
            fcntl.flock(self._lock, fcntl.LOCK_EX)
        self.jar = http.cookiejar.CookieJar()
        device_cookies(device_file, self.jar)
        self.opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
        self.opener.addheaders = [('User-Agent', UA), ('Accept-Language', 'en-US,en;q=0.9')]

    def _open(self, req, tries=3):
        def ask():
            with self.opener.open(req, timeout=60) as r: return r.geturl(), r.read().decode('utf-8', 'replace')
        return _retry(ask, tries, lambda code: code in (429, 503))

    def get(self, path, headers=None):
        req = urllib.request.Request(BASE + path if path.startswith('/') else path, headers=headers or {})
        url, text = self._open(req)
        if '/ap/signin' in url or '/ap/cvf/' in url or re.search(r'<title>[^<]*Sign[- ]?In', text):
            raise NotSignedIn(url)
        return url, text

    def post(self, path, data, headers, tries=3):
        body = data if isinstance(data, bytes) else data.encode()
        req = urllib.request.Request(BASE + path, data=body, headers=headers, method='POST')
        url, text = self._open(req, tries)
        if '/ap/signin' in url:
            raise NotSignedIn(url)
        return text

# ---------------------------------------------------------------- Your Books
def yourbooks_csrf(s):
    url, html = s.get('/yourbooks')
    m = re.search(r'name="anti-csrftoken-a2z"\s+content="([^"]+)"', html) or re.search(r'content="([^"]+)"\s+name="anti-csrftoken-a2z"', html)
    if not m:
        raise NotSignedIn('no anti-csrftoken-a2z on /yourbooks (' + url + ')')
    return m.group(1)

def gql(s, csrf, query):
    hdr = {'Accept': 'application/json, text/plain, */*', 'Content-Type': 'application/json', 'Accept-Language': 'en-us',
           'x-amz-portal-marketplace-id': 'ATVPDKIKX0DER', 'x-client-id': 'your-books', 'anti-csrftoken-a2z': csrf,
           'x-aapi-experimental-params': EXPERIMENT, 'Origin': BASE, 'Referer': BASE + '/yourbooks'}
    last = ''
    for attempt in range(4):
        text = s.post('/kindle-reader-api', json.dumps({'query': query}), hdr)
        try:
            r = json.loads(text)
        except json.JSONDecodeError:
            raise NotSignedIn('non-JSON from kindle-reader-api: ' + text[:120])
        if r.get('errors'):
            if any(e.get('message') == 'Unauthorized' or (e.get('extensions') or {}).get('code') == 401 for e in r['errors']):
                raise NotSignedIn('kindle-reader-api: Unauthorized')   # /yourbooks still renders a csrf token when signed out
            raise RuntimeError('graphql: ' + json.dumps(r['errors'])[:300])
        d = r.get('data')
        if d and d.get('getCustomerLibrary') is not None:
            return d
        last = text[:200]
        time.sleep(3 * (attempt + 1))           # Amazon occasionally answers {"data":{"getCustomerLibrary":null}}
    raise RuntimeError('graphql: empty payload after retries: ' + last)

def library(s, csrf, group):
    after, nodes = '', []
    for _ in range(80):
        q = (f'query X {{ getCustomerLibrary {{ books(after: "{after}", first: 100, sortBy: {{sortField: ACQUISITION_DATE, sortOrder: DESCENDING}}, '
             f'selectionCriteria: {{tags: [], query: "{SEL}"}}, groupBySeries: {str(group).lower()}) {{ pageInfo {{ hasNextPage endCursor }} totalCount {{ number }} '
             f'edges {{ node {{ asin relationshipType relationshipSubType relationshipCreationDate __typename '
             f'... on CustomerLibraryBorrowedSingleBookNode {{ activeBorrow {PROD} }} ... on CustomerLibrarySingleBookNode {{ {PROD} }} '
             f'... on CustomerLibraryBookSeriesNode {{ acquiredCount series {{ asin product {{ asin title {{ displayString }} }} }} }} }} }} }} }} }}')
        b = gql(s, csrf, q)['getCustomerLibrary']['books']
        nodes += [e['node'] for e in b['edges']]
        if not b['pageInfo']['hasNextPage']: break
        after = b['pageInfo']['endCursor']
    return nodes

def series_books(s, csrf, sid):
    after, books, meta = '', [], None
    for _ in range(5):
        q = (f'query X {{ getCustomerLibrary {{ series(seriesId: "{sid}", libraryType: OWNED) {{ asin product {{ asin title {{ displayString }} }} '
             f'books(after: "{after}", first: 100, sortBy: {{sortField: SERIES_POSITION, sortOrder: ASCENDING}}, selectionCriteria: {{tags: [], query: "{SEL}"}}, totalCountFilterStrategy: TITLE_SET_DEDUPE) '
             f'{{ pageInfo {{ hasNextPage endCursor }} totalCount {{ number }} edges {{ node {{ asin relationshipType relationshipSubType relationshipCreationDate __typename '
             f'... on CustomerLibraryBorrowedSingleBookNode {{ activeBorrow }} {PROD} }} }} }} }} }} }}')
        try:
            d = gql(s, csrf, q)
        except RuntimeError as e:
            if 'empty payload' in str(e): return None   # series product gone from Amazon; keep its books as a title group
            raise
        sr = (d.get('getCustomerLibrary') or {}).get('series')
        if not sr: return None
        meta = {'asin': sr['asin'], 'product': sr['product'], 'totalCount': sr['books']['totalCount']}
        books += [e['node'] for e in sr['books']['edges']]
        if not sr['books']['pageInfo']['hasNextPage']: break
        after = sr['books']['pageInfo']['endCursor']
    return {'meta': meta, 'books': books}

# ---------------------------------------------------------------- Manage Your Content
MYCD_PAGE = '/hz/mycd/digital-console/contentlist/booksAll/dateDsc/'

def mycd_csrf(s):
    url, html = s.get(MYCD_PAGE)
    m = re.search(r'var csrfToken\s*=\s*"([^"]+)"', html)
    if not m:
        raise NotSignedIn('no csrfToken on Manage Your Content (' + url + ')')
    return m.group(1)

def listing(s, csrf, **only):
    """Everything Manage Your Content lists, as Amazon gives it. only: narrower itemStatusList or originTypes."""
    def call(ai):
        body = urllib.parse.urlencode({'activity': 'GetContentOwnershipData', 'activityInput': json.dumps(ai), 'clientId': 'MYCD_WebService', 'csrfToken': csrf})
        text = s.post('/hz/mycd/digital-console/ajax', body, {'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8', 'Accept': 'application/json', 'Origin': BASE, 'Referer': BASE + MYCD_PAGE, 'X-Requested-With': 'XMLHttpRequest'})
        r = json.loads(text)
        if not r.get('success'): raise RuntimeError('mycd: ' + text[:200])
        return r['GetContentOwnershipData']
    base = {'contentType': 'Ebook', 'contentCategoryReference': 'booksAll', 'itemStatusList': ['Active', 'Expired'], 'excludeExpiredItemsFor': [],
            'originTypes': ['Purchase', 'PublicLibraryLending', 'PersonalLending', 'Sample', 'ComicsUnlimited', 'KOLL', 'RFFLending', 'Pottermore', 'Prime', 'Rental', 'DeviceRegistration', 'FreeTrial', 'KindleUnlimited', 'Comixology', 'Sharing'],
            'showSharedContent': True, 'isExtendedMYK': False, 'surfaceType': 'LargeDesktop', **only}
    items, start, total = [], 0, -1
    for _ in range(80):
        base['fetchCriteria'] = {'sortOrder': 'DESCENDING', 'sortIndex': 'DATE', 'startIndex': start, 'batchSize': 100, 'totalContentCount': total}
        g = call(base)
        got = g.get('items') or []
        if not got: break
        total = g['numberOfItems']
        items += got
        start += len(got)
        if start >= total: break
        time.sleep(PAUSE)
    return items

def content(s, names):
    """What Manage Your Content lists, in short. names: {device: name}."""
    items = [{'a': i['asin'], 't': i['title'], 'ot': i['originType'], 'rs': i.get('readStatus'), 'st': i.get('statusFromPlatformSearch'), 'd': i.get('acquiredDate'),
              'dev': list((i.get('targetDevices') or {}).keys()), 'ex': list((i.get('excludedDeviceMap') or {}).keys()),
              **({'col': {c['collectionId']: c['collectionName'] for c in i['collectionList'] or []}} if 'collectionList' in i else {})} for i in listing(s, mycd_csrf(s))]
    return {'own': items, 'devmap': names, 'unknown_devices': sorted({d for i in items for d in i['dev']} - set(names))}

class Refused(Exception): pass

class Account:
    """Changes to the account, as the Content and Devices page makes them (recorded in December 2026)."""
    def __init__(self, session): self.session, self.csrf = session, mycd_csrf(session)

    def ask(self, name, args, tries=3, said_so=True):
        body = urllib.parse.urlencode({'clientId': 'MYCD_WebService', 'csrfToken': self.csrf, 'data': json.dumps({'param': {name: args}})})
        text = self.session.post('/hz/mycd/ajax', body, {'Content-Type': 'application/x-www-form-urlencoded; charset=UTF-8', 'Accept': 'application/json',
                                 'Origin': BASE, 'Referer': BASE + MYCD_PAGE, 'X-Requested-With': 'XMLHttpRequest'}, tries=tries)
        time.sleep(CHANGE_PAUSE)
        answer = json.loads(text).get(name) or {}
        if said_so and not answer.get('success'): raise Refused(f'{name}: {text[:200]}')
        return answer

    def devices(self):
        """Not recorded from the page but known from other programs, so nothing may depend on it."""
        rows = self.ask('GetDevices', {}, said_so=False).get('devices')
        if not isinstance(rows, list) or not all(isinstance(r, dict) for r in rows): raise Refused('GetDevices: no list of devices')
        return rows

    def create(self, name):
        # Asked once: a second try after a lost answer would make a second collection.
        return self.ask('CreateCollection', {'collectionName': name}, tries=1)['newCollectionItem']['collectionId']

    def change(self, verb, collection, asins):
        self.ask({'add': 'AddContentToCollection', 'remove': 'RemoveContentsFromCollection'}[verb],
                 {'collectionList': [{'collectionId': collection}], 'contentList': [{'asin': a} for a in asins],
                  'categoryList': [{'category': 'KindleEBook'} for _ in asins]})

    def change_most(self, verb, collection, asins, works):
        """The books Amazon refused. One of them makes it refuse the whole request, so then each is tried alone.
        When it refuses all of several, or the only one of a collection not known to work, the fault is not the book's."""
        try:
            self.change(verb, collection, asins); return []
        except Refused:
            if len(asins) == 1:
                if works: return asins
                raise
            refused = []
            for a in asins:
                try: self.change(verb, collection, [a])
                except Refused: refused.append(a)
            if len(refused) == len(asins): raise
            return refused

# ---------------------------------------------------------------- series + product pages
MONTHS = 'January|February|March|April|May|June|July|August|September|October|November|December'

def series_page(s, sid):
    _, html = s.get(f'/dp/{sid}')
    chunks = re.split(r'id="series-childAsin-item_', html)[1:]
    pre, items = [], []
    for i, c in enumerate(chunks):
        c = c[:12000]   # one item block; the last chunk would otherwise run to the end of the page
        asin = (re.search(r'/(?:gp/product|dp)/([A-Z0-9]{10})', c) or [None, None])[1]
        img = re.search(r'<img[^>]+alt="([^"]*)"[^>]+src="https://m\.media-amazon\.com/images/(?:[^"]*?/)?I/([A-Za-z0-9+%-]+)\.', c)
        item = {'num': str(i + 1), 'asin': asin, 'title': html_unescape(html_unescape(img.group(1))) if img else None, 'img': img.group(2) if img else None}   # Amazon double-encodes alt text (&amp;#39;)
        items.append(item)
        # some unreleased books (KU titles especially) have no pre-order button, only "will be auto-delivered to your Kindle on <date>"
        if 'a-button-preorder' in c or 'Pre-order with 1-Click' in c or 'auto-delivered to your Kindle' in c:
            date = re.search(r'auto-delivered to your Kindle on\s*(?:<[^>]+>\s*)*((?:' + MONTHS + r')\s+\d{1,2},\s+\d{4})', c)
            date = date.group(1) if date else (re.search(r'\b(' + MONTHS + r')\s+\d{1,2},\s+\d{4}', c) or [None])[0]
            pre.append(dict(item, date=date))
    return {'title': re.sub(r'\s+', ' ', (re.search(r'<title>([^<]*)', html) or [None, ''])[1]), 'count': len(chunks), 'pre': pre, 'items': items}

def book_series_id(s, asin):
    _, html = s.get(f'/dp/{asin}')
    m = re.search(r'href="[^"]*?/dp/([A-Z0-9]{10})[^"]*"[^>]*>\s*(?:<[^>]+>\s*)*Book \d+ of \d+', html)
    if not m:
        m = re.search(r'Book \d+ of \d+[^<]{0,80}</a>', html)  # different markup; give up gracefully
        return None
    return m.group(1)

def product_genre(s, asin):
    _, html = s.get(f'/dp/{asin}')
    text = re.sub(r'<[^>]+>', ' ', html)
    ranks = [re.sub(r'\s*\((Kindle Store|Books|Audible Books & Originals)\)', '', r).strip() for r in re.findall(r'#[\d,]+ in ([^#\n]{3,80}?)(?=\s{2,}|\s#|$)', text)]
    crumbs = re.findall(r'<a[^>]+class="a-link-normal a-color-tertiary"[^>]*>\s*([^<]+?)\s*</a>', html)
    return {'r': ranks[:4], 'c': [re.sub(r'\s+', ' ', c).strip() for c in crumbs][:6]}

def check(s):
    """Cheapest real proof the session works: one-book library query + the Manage Your Content page.
    Raises NotSignedIn."""
    csrf = yourbooks_csrf(s)
    q = ('query X { getCustomerLibrary { books(after: "", first: 1, sortBy: {sortField: ACQUISITION_DATE, sortOrder: DESCENDING}, '
         'selectionCriteria: {tags: [], query: ""}, groupBySeries: false) { totalCount { number } } } }')
    n = gql(s, csrf, q)['getCustomerLibrary']['books']['totalCount']['number']
    s.get('/hz/mycd/digital-console/contentlist/booksAll/dateDsc/')
    return n

# ---------------------------------------------------------------- the Kindle app's service
HOST = 'https://cde-ta-g7g.amazon.com'

def location(answer):
    """The answer is a Mobipocket sidecar: 'BPAR', its size, a number, then the position. 150 of those are a location."""
    at = answer.find(b'BPAR', 78)   # before that it is the file's type
    pos = int.from_bytes(answer[at + 12:at + 16], 'big') if at > 0 else 0
    return pos // 150 + 1 if 0 < pos < 2 ** 31 else None

def pages(page):
    text = re.sub(r'\s+', ' ', html.unescape(re.sub(r'<[^>]+>', ' ', page)))
    m = re.search(r'Print length\D{0,60}?([\d,]+) pages', text)
    return int(m[1].replace(',', '')) if m else None

def signed(device, path):
    key, der = device['device_private_key'], '-----BEGIN' not in device['device_private_key']
    now = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    r, w = os.pipe()   # so the key is neither in a file nor in the process list
    os.write(w, base64.b64decode(key) if der else key.encode()); os.close(w)
    try:
        done = subprocess.run(['openssl', 'dgst', '-sha256', '-sign', f'/dev/fd/{r}', '-keyform', 'DER' if der else 'PEM'], check=True,
                              input=f"GET\n{path}\n{now}\n\n{device['adp_token']}".encode(), capture_output=True, pass_fds=[r])
    finally: os.close(r)
    return {'x-adp-token': device['adp_token'], 'x-adp-alg': 'SHA256withRSA:1.0', 'x-adp-signature': base64.b64encode(done.stdout).decode() + ':' + now}

class Kindle:
    """One person's Kindle app: the places are those of the account it is registered to. session: whoever's, for the book pages."""
    def __init__(self, file, session): self.device, self.session = json.loads(Path(file).read_text()), session

    def place(self, asin):
        path = f'/FionaCDEServiceEngine/sidecar?type=EBOK&key={asin}'
        def ask():   # signed again each time: a signature holds the time
            with urllib.request.urlopen(urllib.request.Request(HOST + path, headers=signed(self.device, path)), timeout=30) as r: return location(r.read())
        try: return _retry(ask, 2, lambda code: code >= 500)   # one hiccup in some hundred requests should not end the run
        except urllib.error.HTTPError as e:
            if e.code == 404: return None   # never opened
            raise

    def length(self, asin):
        try: _, page = self.session.get(f'/dp/{asin}')
        except urllib.error.HTTPError as e:
            if e.code in (404, 410): return None   # no longer in the store: a book you have that Amazon stopped selling
            raise
        if 'validateCaptcha' in page: raise RuntimeError('Amazon wants to see a person')
        return pages(page)

