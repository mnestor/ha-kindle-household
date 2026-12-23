"""The Settings page's side of the server: what it shows, and what it may change."""
import re, smtplib
from . import accounts, connect, db, mail_changes, mail_releases, marks, places

MAIL = {'host': str, 'port': int, 'security': str, 'user': str, 'password': str, 'from': str, 'to': str, 'link': str}
ADDRESS = re.compile(r'[^@\s]+@[^@\s]+\.[^@\s]+\Z')
CLOSED = 'Only somebody who manages Home Assistant can change this.'

class NotAllowed(Exception): pass

def devices(data):
    """Kindles nobody has named, with the number of books on them: one of them may be the second reader's."""
    count = {}
    doc = db.read(data, 'devices') or {'own': [], 'devmap': {}}
    for i in doc['own']:
        for d in i['dev']:
            if d not in doc['devmap']: count[d] = count.get(d, 0) + 1
    return [{'id': d, 'books': n} for d, n in sorted(count.items(), key=lambda x: -x[1])]

def show(data, viewer, integration=None):
    """viewer: {id, name, admin}. integration: how the Home Assistant integration reaches this app."""
    people, users = marks.people(data), db.table(data, 'users')
    signed, mail, options = accounts.load(data), db.read(data, 'mail', {}), db.read(data, 'options', {})
    filed = {p for who in marks.readers(data).values() for p in who}
    readers = []
    for p in people:
        own = marks.state(data, p['id'])['settings']
        you = bool(p['user']) and p['user'] == viewer['id']; sees = you or viewer['admin']
        readers.append({**p, 'user': p['user'] if sees else bool(p['user']), 'you': you, 'account': signed.get(p['id']), 'first': p is people[0],
                        'alerts': bool(own.get('alerts')), 'email': (own.get('email') or '') if sees else '', 'empty': p['id'] not in filed})
    shared = {'mail': {'host': bool(mail.get('host'))}} if not viewer['admin'] else {'integration': integration, 'users': [{'id': i, 'name': n} for i, n in users.items()], 'devices': devices(data),
                                                                                     'mail': {**{k: v for k, v in mail.items() if k != 'password'}, 'password': bool(mail.get('password'))}}
    return {'you': viewer, 'readers': readers, 'most': marks.MOST, 'hardcover': bool(options.get('hardcover')),
            'collections': options.get('collections', bool((db.read(data, 'collections') or {}).get('weekly'))),
            'trouble': [what for file, what in mail_changes.BROKEN.items() if (data / file).exists()],
            'connect': db.read(data, 'connect'), 'imported': db.read(data, 'imported'), 'importing': (db.path(data).with_name('upload.db')).exists(),
            'library': (db.read(data, 'library') or {}).get('total'), 'last_sync': db.read(data, 'last_sync'),
            **shared}

def _text(value, most=300):
    if not isinstance(value, str) or len(value) > most or re.search(r'[\x00-\x1f]', value): raise ValueError('a line of text')
    return value.strip()

def _mail(data, doc, viewer):
    if not isinstance(doc, dict) or set(doc) - set(MAIL): raise ValueError('mail: unknown field')
    mail = {**db.read(data, 'mail', {})}
    for name, value in doc.items():
        if name == 'port':
            if not isinstance(value, int) or isinstance(value, bool) or not 0 < value < 65536: raise ValueError('The port is a number from 1 to 65535.')
            mail[name] = value
        else: mail[name] = _text(value)
    if mail.get('security', 'none') not in ('none', 'starttls', 'tls'): raise ValueError('security: none, starttls or tls')
    for name in ('from', 'to'):
        if mail.get(name) and not ADDRESS.match(mail[name]): raise ValueError(f'“{mail[name]}” is not an email address.')
    if mail.get('host') and not mail.get('from'): raise ValueError('Fill in the address the emails come from.')
    if mail.get('link') and not re.match(r'https?://', mail['link']): raise ValueError('The address of the app starts with http:// or https://.')
    db.write(data, 'mail', {'port': 25, 'security': 'none', **mail})

def _test_mail(data, to, viewer):
    mail = mail_releases.server(data)
    if not mail: raise ValueError('Save the mail server first.')
    if not ADDRESS.match(_text(to)): raise ValueError('Fill in an email address to send the test to.')
    try: mail_releases.send(mail, 'Series shelf: test email', 'If you can read this, the emails work.\n', to=to)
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

def _me(data, person, viewer):
    known = {p['id']: p for p in marks.people(data)}
    if person not in known: raise ValueError('no such reader')
    if known[person]['user'] not in (None, viewer['id']) and not viewer['admin']: raise NotAllowed('Somebody else uses this shelf already.')
    marks.set_person(data, person, user=viewer['id'])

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

def _collections(data, value, viewer):
    _option('collections', _switch)(data, value, viewer)
    if value: marks.ask(data, marks.KINDLE)

def _join(data, name, viewer): marks.join(data, _text(name))
def _leave(data, person, viewer):
    if places.app(data, person, marks.ids(data)[0]).exists(): raise ValueError('An Amazon account is connected for this reader.')
    marks.leave(data, person)

# name: (work, whether only somebody who manages Home Assistant may do it; the others look for themselves)
CHANGES = {'join': (_join, True), 'leave': (_leave, True), 'mail': (_mail, True), 'test_mail': (_test_mail, True), 'collections': (_collections, True),
           'hardcover': (_option('hardcover', lambda v: _text(v, 2000)), True), 'me': (_me, False), 'reader': (_reader, False), 'connect': (_connect, False)}

def change(data, doc, viewer):
    """doc: one change, {name: what}."""
    if len(doc) != 1 or not set(doc) <= set(CHANGES): raise ValueError('one change at a time')
    [(name, what)] = doc.items(); work, managed = CHANGES[name]
    if managed and not viewer['admin']: raise NotAllowed(CLOSED)
    if name in ('reader', 'connect') and not isinstance(what, dict): raise ValueError(f'{name}: an object')
    work(data, what, viewer)
