"""The Settings page's side of the server: what it shows, and what it may change."""
import html, re, smtplib
from . import accounts, collections_, connect, db, devices as gadgets, mail_changes, mail_releases, marks, places, progress, standalone, upload

ADDRESS = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+\Z')
CLOSED = 'Only an administrator can change this.'

class NotAllowed(Exception): pass

def devices(data):
    """Every Kindle, phone and tablet with books on it, the fullest first, and those that have an owner. name: given
    here. called: Amazon's name, when it is known. The newest titles help to tell which one it is."""
    whose, names, called = marks.devices(data), db.read(data, 'device_names', {}), db.read(data, 'amazon_names', {})
    on = {d: {} for d in whose}
    for i in gadgets.books(data):
        for d in i['dev']: on.setdefault(d, {}).setdefault(i['a'], html.unescape(i['t']))
    return [{'id': d, 'name': names.get(d, ''), 'called': called.get(d, ''), 'person': whose.get(d), 'books': len(titles), 'titles': [*titles.values()][:2]} for d, titles in sorted(on.items(), key=lambda x: (-len(x[1]), x[0]))]

def keep_users(data, doc):
    """Everybody who can log in to Home Assistant, as its integration says."""
    rows = doc.get('users')
    if not isinstance(rows, list) or not all(isinstance(r, dict) and all(isinstance(r.get(k), str) and 0 < len(r[k]) <= 200 for k in ('id', 'name')) for r in rows): raise ValueError('users: a list of id and name')
    new = {r['id']: r['name'] for r in rows}
    if new != db.read(data, 'ha_users'): db.write(data, 'ha_users', new)
    return {'ok': True}

def _all_users(data):
    """Not behind a proxy: whom Home Assistant knows is somebody else there."""
    return None if standalone.on() else db.read(data, 'ha_users')

def users(data):
    """{id: name} to choose from. The integration knows everybody (ha_users); without it only who opened the app is known
    (users). Two lists, because the first is replaced as a whole, and the second keeps growing."""
    return _all_users(data) or db.table(data, 'users')

def show(data, viewer, integration=None):
    """viewer: {id, name, admin}. integration: how the Home Assistant integration reaches this app."""
    people = marks.people(data)
    signed, mail, options = accounts.load(data), db.read(data, 'mail', {}), db.read(data, 'options', {})
    going = db.read(data, 'connect')
    if going and not viewer['admin'] and viewer['id'] not in {p['user'] for p in people if p['id'] == going['person']}: going = {k: going[k] for k in ('person', 'state')}   # the code and the name are for who connects
    filed = {p for who in marks.readers(data).values() for p in who}
    readers = []
    for p in people:
        own = marks.state(data, p['id'])['settings']
        you = bool(p['user']) and p['user'] == viewer['id']; sees = you or viewer['admin']
        readers.append({**p, 'user': p['user'] if sees else bool(p['user']), 'you': you, 'account': signed.get(p['id']), 'first': p is people[0],
                        'alerts': bool(own.get('alerts')), 'email': (own.get('email') or '') if sees else '', 'empty': p['id'] not in filed})
    shared = {'mail': {'host': bool(mail.get('host'))}} if not viewer['admin'] else {'integration': integration, 'users': [{'id': i, 'name': n} for i, n in users(data).items()], 'all_users': bool(_all_users(data)), 'devices': devices(data), 'copies': upload.copies(data),
                                                                                     'link': options.get('link', ''), 'mail': {k: mail[k] for k in ('host', 'from', 'to') if mail.get(k)}}
    return {'proxied': standalone.on(), 'you': viewer, 'readers': readers, 'most': marks.MOST, 'shared': accounts.shared(data), 'times': db.read(data, 'schedule', {}).get('times'),
            'collections': options.get('collections', bool((db.read(data, 'collections') or {}).get('weekly'))),
            'hardcover': db.read(data, 'hardcover', {}),
            'trouble': [*(what for file, what in mail_changes.BROKEN.items() if file != collections_.BROKEN and (data / file).exists()), *collections_.trouble(data)],
            'connect': going, 'imported': db.read(data, 'imported'), 'importing': (db.path(data).with_name('upload.db')).exists(),
            'library': (db.read(data, 'library') or {}).get('total'), 'last_sync': db.read(data, 'last_sync'), 'sync': progress.show(data), 'shelves': bool(db.keys(data, 'pages')) or progress.show(data)['state'] != 'idle',
            **shared}

def _text(value, most=300):
    if not isinstance(value, str) or len(value) > most or re.search(r'[\x00-\x1f]', value): raise ValueError('a line of text')
    return value.strip()

def _test_mail(data, to, viewer):
    mail = mail_releases.server(data)
    if not mail: raise ValueError('The mail server is not set yet. It is in the configuration of the app.')
    if not ADDRESS.match(_text(to)): raise ValueError('Fill in an email address to send the test to.')
    try: mail_releases.send(mail, 'Kindle household: test email', 'If you can read this, the emails work.\n', to=to)
    except (OSError, smtplib.SMTPException) as e: raise ValueError(f'The mail server did not take it: {e}') from None

def _reader(data, doc, viewer):
    """The fields of one reader: their own emails are everybody's own business, the rest is for who manages the app."""
    person, own = doc.pop('id', None), {k: doc.pop(k) for k in ('alerts', 'email') if k in doc}
    known = {p['id']: p for p in marks.people(data)}
    if person not in known: raise ValueError('no such reader')
    if not viewer['admin'] and (doc or known[person]['user'] != viewer['id']): raise NotAllowed(CLOSED)
    if own.get('email') and not ADDRESS.match(_text(own['email'])): raise ValueError(f"“{own['email']}” is not an email address.")
    if own.get('alerts') and not (own.get('email') or marks.state(data, person)['settings'].get('email')): raise ValueError('Fill in the email address first.')
    if doc: marks.set_person(data, person, **{k: v or None for k, v in doc.items()})
    if own: marks.change(data, person, {}, own)

def _device(data, doc, viewer):
    if not isinstance(doc, dict) or set(doc) - {'id', 'person', 'name'} or len(doc) < 2: raise ValueError('device: an id, and a person or a name')
    if doc['id'] not in {d['id'] for d in devices(data)}: raise ValueError('no such device')
    if 'name' in doc: db.write(data, 'device_names', {**db.read(data, 'device_names', {}), doc['id']: _text(doc['name'], 60)})
    if 'person' in doc: marks.give_device(data, doc['id'], doc['person']); marks.ask(data, marks.REBUILD)

def _connect(data, doc, viewer):
    person = doc.get('person')
    if not viewer['admin'] and viewer['id'] not in {p['user'] for p in marks.people(data) if p['id'] == person}: raise NotAllowed(CLOSED)
    connect.order(data, person, doc.get('do'), doc.get('id'))

def _option(name, check):
    def change(data, value, viewer): db.write(data, 'options', {**db.read(data, 'options', {}), name: check(value)})
    return change

def _switch(value):
    if not isinstance(value, bool): raise ValueError('on or off')
    return value

def _link(value):
    if not re.match(r'https?://', _text(value)): raise ValueError('The address of the app starts with http:// or https://.')
    return value.strip()

def _collections(data, value, viewer):
    _option('collections', _switch)(data, value, viewer)
    if value: marks.ask(data, marks.KINDLE)

def _shared(data, value, viewer):
    _option('shared', _switch)(data, value, viewer)
    marks.ask(data, marks.REBUILD)

def _begin(data, name, viewer):
    """The first reader is the administrator who connects the account that has the library."""
    if marks.ids(data): raise ValueError('There is a first reader already.')
    person = marks.join(data, _text(name)); marks.set_person(data, person, user=viewer['id'])
    connect.order(data, person, 'start')

def _join(data, doc, viewer):
    if not isinstance(doc, dict) or set(doc) - {'name', 'user'}: raise ValueError('join: a name, and a login')
    if doc.get('user') and doc['user'] not in users(data): raise ValueError('This login is not known any more.')
    person = marks.join(data, _text(doc.get('name')))
    if doc.get('user'): marks.set_person(data, person, user=doc['user'])

def _leave(data, person, viewer):
    if places.app(data, person, marks.ids(data)[0]).exists(): raise ValueError('An Amazon account is connected for this reader.')
    marks.leave(data, person)

def _restore(data, name, viewer): upload.restore(data, name)

# name: (work, whether only somebody who manages Home Assistant may do it; the others look for themselves)
CHANGES = {'begin': (_begin, True), 'join': (_join, True), 'shared': (_shared, True), 'leave': (_leave, True), 'restore': (_restore, True), 'link': (_option('link', _link), True), 'test_mail': (_test_mail, True), 'collections': (_collections, True), 'device': (_device, True),
           'reader': (_reader, False), 'connect': (_connect, False)}

def change(data, doc, viewer):
    """doc: one change, {name: what}."""
    if len(doc) != 1 or not set(doc) <= set(CHANGES): raise ValueError('one change at a time')
    [(name, what)] = doc.items(); work, managed = CHANGES[name]
    if managed and not viewer['admin']: raise NotAllowed(CLOSED)
    if name in ('reader', 'connect') and not isinstance(what, dict): raise ValueError(f'{name}: an object')
    work(data, what, viewer)
