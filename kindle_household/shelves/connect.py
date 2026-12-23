"""Connecting an Amazon account: Amazon shows the way with a code that its owner types at amazon.com/code.

What comes back are the keys of a Kindle app registered to that account, the same as a phone gets. They are the sign-in
for everything here, so only this job and the ones that ask Amazon ever hold them: the web process gives the orders
(DIR/marks/connect-wanted: {person, do: start | confirm | cancel, id}) and shows how it goes (the document `connect`:
{id, person, state, code, until, account, text}). Nothing replaces a sign-in that works before the new one was tried
and somebody confirmed the name on the account: the wrong account would fill the shelves with somebody else's books.
"""
import json, os, secrets, tempfile, time, urllib.error, urllib.request, uuid
from pathlib import Path
from . import accounts, amazon, collections_, db, marks, places, progress
from .amazon import log

API = 'https://api.amazon.com'
WAIT, EVERY, CONFIRM = 600, 5, 900   # seconds
OVER = ('done', 'failed', 'cancelled')

class Stopped(Exception): """With what to tell the person."""
class Cancelled(Exception): pass

def post(path, body):
    """The answer; Amazon also answers a refusal with JSON."""
    req = urllib.request.Request(API + path, json.dumps(body).encode(), {'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        try: return json.loads(e.read())
        except ValueError: return {}

def registration():
    serial = uuid.uuid4().hex.upper()
    return {'domain': 'Device', 'app_version': '7.21', 'device_serial': serial, 'device_type': 'A3NWHXTQ4EBCZS', 'device_name': f'Kindle household {serial[:4]}',
            'os_version': '18.0', 'software_version': '1210000000', 'device_model': 'iPhone', 'app_name': 'Kindle'}

def keys(data, done):
    """What a sign-in file holds, or None when Amazon left something out."""
    tokens = done.get('tokens') or {}; bearer, mac = tokens.get('bearer') or {}, tokens.get('mac_dms') or {}
    if not (bearer.get('refresh_token') and mac.get('adp_token') and mac.get('device_private_key')): return None
    return {'refresh_token': bearer['refresh_token'], 'adp_token': mac['adp_token'], 'device_private_key': mac['device_private_key'], 'serial': data['device_serial'],
            'device_type': data['device_type'], 'device_name': data['device_name'], 'app_name': data['app_name'], 'app_version': data['app_version'], 'domain': 'com'}

def write_private(file, doc):
    new = Path(file).with_suffix('.new')
    new.unlink(missing_ok=True)
    with os.fdopen(os.open(new, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), 'w') as f: json.dump(doc, f)
    new.replace(file)

class Job:
    def __init__(self, data, order, ask=post, sleep=time.sleep, clock=time.time):
        self.data, self.person, self.id, self.ask, self.sleep, self.clock = data, order['person'], order['id'], ask, sleep, clock
        self.name = next(p['name'] for p in marks.people(data) if p['id'] == self.person)
        self.device = None

    def say(self, state, **more): db.write(self.data, 'connect', {'id': self.id, 'person': self.person, 'state': state, 'at': self.clock(), **more})

    def order(self):
        """What the person decided since, or None."""
        wanted = json.loads(marks.asked(self.data, marks.CONNECT) or '{}')
        if wanted.get('id') != self.id or wanted.get('do') == 'cancel': raise Cancelled   # another one was started, or this one stopped
        return wanted['do'] if wanted['do'] != 'start' else None

    def pause(self, seconds):
        """Waits, but not long after a click on Cancel."""
        end = self.clock() + seconds
        while self.clock() < end: self.order(); self.sleep(1)

    def sign_in(self):
        data = registration()
        pair = self.ask('/auth/create/codepair', {'code_data': data})
        if not (pair.get('public_code') and pair.get('private_code')): raise Stopped('Amazon gave no code. Try again in a few minutes.')
        end = self.clock() + WAIT
        self.say('code', code=pair['public_code'], until=end)
        body = {'requested_token_type': ['bearer', 'mac_dms', 'website_cookies'], 'cookies': {'website_cookies': [], 'domain': '.amazon.com'}, 'registration_data': data,
                'auth_data': {'code_pair': {'public_code': pair['public_code'], 'private_code': pair['private_code']}}, 'requested_extensions': ['device_info', 'customer_info']}
        while self.clock() < end:
            self.pause(EVERY)
            try: done = (self.ask('/auth/register', body).get('response') or {}).get('success')
            except OSError as e: log('connect: no answer:', type(e).__name__); continue   # the connection may only be away for a moment
            if done: break
        else: raise Stopped('The code was not entered within 10 minutes, so it no longer works. Start again for a new one.')
        self.device = data['device_name']
        found = keys(data, done)
        if not found: raise Stopped('Amazon signed in, but left out keys that are needed here.')
        return found, ((done.get('extensions') or {}).get('customer_info') or {}).get('name') or ''

    def try_out(self, found):
        """What this sign-in can do, in words. Raises Stopped when that is not enough."""
        order = marks.ids(self.data)
        with tempfile.TemporaryDirectory(dir=self.data) as folder:
            file = Path(folder) / 'device.json'; write_private(file, found)
            try: titles = amazon.check(amazon.Session(Path(folder)))
            except amazon.NotSignedIn: raise Stopped('Amazon gave the keys, but does not accept them.') from None
            if self.person == order[0]:
                known = (db.read(self.data, 'library') or {}).get('total') or 0
                if titles < known / 2: raise Stopped(f'This account has {titles:,} titles and your library has {known:,}, so it looks like the wrong account.')
                return f'It has {titles:,} titles. The library is read from this account.'
            return self.places(amazon.Kindle(file, None))

    def places(self, kindle):
        page = db.table(self.data, 'pages').get(self.person) or {'series': [], 'standalone': []}
        books = [b['a'] for s in page['series'] if self.person in s.get('by', []) for b in s['books']] + [b['a'] for b in page['standalone'] if self.person in b.get('by', [])]
        refused = 0
        for a in books[:8]:
            try: at = kindle.place(a)
            except urllib.error.HTTPError as e: log('connect: place:', e.code); refused += 1; continue
            if at: return 'Reading places work: one was found in a book on this shelf.'
        if books and refused == min(8, len(books)): return 'Amazon does not show this account the reading places of the shared books, so this shelf will have none.'
        return 'It works. None of the books tried has a reading place yet.'

    def keep(self, found, account):
        first = marks.ids(self.data)[0]; file = places.app(self.data, self.person, first)
        before = json.loads(file.read_text()).get('device_name') if file.exists() else None
        write_private(file, found)
        known = accounts.load(self.data).get(self.person, {}).get('name')
        if known and account and known != account: collections_.forget(self.data, None if self.person == first else self.person)
        accounts.note(self.data, self.person, True, name=account, device=self.device)
        marks.ask(self.data, marks.KINDLE)
        if self.person == first: progress.reconnected(self.data)
        if self.person == first: marks.ask(self.data, marks.BOOKS if progress.ended_once(self.data) else marks.FULL)
        old = f' At Amazon, under Content & Devices, you can now remove “{before}”.' if before else ''
        self.say('done', account=account, text=f'{self.name} is connected.' + old)

    def run(self):
        self.say('asking')
        try:
            found, account = self.sign_in()
            self.say('checking', account=account)
            can = self.try_out(found)
            same = [p['name'] for p in marks.people(self.data) if p['id'] != self.person and account and accounts.load(self.data).get(p['id'], {}).get('name') == account]
            self.say('found', account=account, text=can, same=same[0] if same else None)
            end = self.clock() + CONFIRM
            while self.clock() < end:
                if self.order() == 'confirm': return self.keep(found, account)
                self.sleep(1)
            raise Stopped('Nobody confirmed it, so nothing was changed.')
        except Cancelled: self.over('cancelled', 'Stopped. Nothing was changed.')
        except Stopped as e: self.over('failed', str(e))
        except Exception as e:
            self.over('failed', 'Amazon could not be reached, or gave an answer that makes no sense. Nothing was changed. Try again later.'); raise

    def over(self, state, text):
        left = f' At Amazon, under Content & Devices, remove the device “{self.device}”.' if self.device else ''
        if db.read(self.data, 'connect', {}).get('id') == self.id: self.say(state, text=text + left)

def order(data, person, do, id=None):
    """From the web process. Returns how it stands."""
    if person not in marks.ids(data) or do not in ('start', 'confirm', 'cancel'): raise ValueError('connect: a reader, and start, confirm or cancel')
    if accounts.shared(data) and person != marks.ids(data)[0]: raise ValueError('The readers share one Amazon account, so there is no second one to connect.')
    now = db.read(data, 'connect', {})
    if do == 'start':
        now = {'id': secrets.token_hex(8), 'person': person, 'state': 'asking', 'at': time.time()}
        db.write(data, 'connect', now)
    elif id != now.get('id') or now.get('person') != person or now['state'] in OVER or do == 'confirm' and now['state'] != 'found': raise ValueError('this is no longer going on')
    marks.ask(data, marks.CONNECT, person=person, do=do, id=now['id'])
    return now

def run(data):
    wanted = json.loads(marks.asked(data, marks.CONNECT) or '{}')
    if wanted.get('do') == 'start' and wanted['person'] in marks.ids(data): Job(data, wanted).run()
