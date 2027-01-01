"""Who reads what, and what each of them said about it.

Whose a book is comes as one mark per person, `by:ann`: true or gone. So adding yourself cannot take somebody else off,
and two people filing the same book at the same moment both keep it. Nobody at all: unfiled. `ignored` is the answer of
somebody who does not read it. Used by the web process and by every other command.
"""
import json, re, time, unicodedata
from pathlib import Path
from . import db, sets

SIGNALS = 'marks'   # the folder of the files below; app.py watches them
REBUILD = 'rebuild-wanted'   # written when the pages have to be made again
KINDLE, BOOKS = 'kindle-wanted', 'books-wanted'   # written when the Kindle collections, or new books, are
RETURN = 'return-wanted'   # {asin, sure, at}: a borrowed book to give back
FULL = 'full-wanted'   # everything the weekly run does, now: the first time an account is connected
CONNECT = 'connect-wanted'   # {person, do, id}, see connect.py
LOOKUP = 'lookup-wanted'   # {q} a search of Hardcover, or {behind} the series of printed books just added, see physical.py
IMPORT = 'import-wanted'   # an uploaded database is to replace this one, see upload.py
MOST = 2   # readers: the pages show one other shelf
BY = 'by:'
MOVES = {'status', 'hidden', 'ignored', 'in'}   # with BY, the fields that decide a book's Kindle collection
SHARED = '*'   # person of the fields that say something about the book, not about one reader
KEY = re.compile(r'^[^\x00-\x1f]{1,200}$')


def _number(v): return isinstance(v, (int, float)) and not isinstance(v, bool)
def _text(v): return isinstance(v, str) and len(v) <= 2000
def _place(v):
    return (isinstance(v, dict) and set(v) == {'s', 'n'} and isinstance(v['s'], str) and 0 < len(v['s'].strip()) and len(v['s']) <= 200
            and (v['n'] is None or _number(v['n']) and 0 <= v['n'] < 10000 or _span(v['n'])))
def _span(v): return isinstance(v, list) and len(v) == 2 and all(type(x) is int for x in v) and 0 <= v[0] < v[1] <= v[0] + sets.MOST
def _stop(v):
    return (isinstance(v, dict) and set(v) == {'b', 'c', 'd'} and (v['b'] is None or _number(v['b']) and 0 <= v['b'] < 10000)
            and isinstance(v['c'], str) and len(v['c']) <= 200 and (v['b'] is not None or bool(v['c']))
            and isinstance(v['d'], str) and bool(re.fullmatch(r'\d{4}-\d{2}-\d{2}', v['d'])))
def _list_of(check): return lambda v: isinstance(v, list) and len(v) <= 2000 and all(check(x) for x in v)

FIELDS = {
    'on': _number,
    'rd': _list_of(_number),
    'rda': _list_of(_text),
    'status': lambda v: v in ('paused', 'dropped', 'finished'),
    'fin': lambda v: isinstance(v, list) and len(v) == 2 and all(_number(x) for x in v),   # see page-finished.js
    'stop': _stop,   # where the reader stopped: book number, chapter, and the day they said so
    'in': _place,   # on a single book: the series it belongs to, by title, and its number there, or [first, last] of a set
    'genre': _text,
    'note': _text,
    'stars': lambda v: type(v) is int and 1 <= v <= 5,   # a reader's own rating of the row
    'hidden': lambda v: isinstance(v, bool),   # of a reader; from before there was `ignored` also of somebody who is none, which now means the same
    'ignored': lambda v: isinstance(v, bool),
}
SETTINGS = {'alerts': lambda v: isinstance(v, bool), 'email': _text}

def people(data):
    """[{id, name, user}], in the order they joined. The library is read from the first one's Amazon account."""
    with db.connect(data) as c: return [dict(zip(('id', 'name', 'user'), r)) for r in c.execute('SELECT id, name, user FROM people ORDER BY at, id')]

def devices(data):
    """{device: person}. A reader can have many: Kindles, phones, tablets."""
    with db.connect(data) as c: return dict(c.execute('SELECT id, person FROM devices'))

def give_device(data, device, person):
    """person: None when it is nobody's here."""
    if not isinstance(device, str) or not 0 < len(device) <= 200: raise ValueError('no such device')
    with db.connect(data) as c, db.transaction(c):
        if person is None: c.execute('DELETE FROM devices WHERE id=?', (device,)); return
        if not c.execute('SELECT 1 FROM people WHERE id=?', (person,)).fetchone(): raise ValueError('no such reader')
        c.execute('INSERT OR REPLACE INTO devices VALUES (?,?)', (device, person))

def join(data, name):
    """A new reader. Returns their id."""
    name = ' '.join(str(name).split())
    if not 0 < len(name) <= 40: raise ValueError('a name of 1 to 40 letters')
    plain = re.sub(r'[^a-z0-9]+', '-', unicodedata.normalize('NFKD', name).encode('ascii', 'ignore').decode().lower()).strip('-') or 'reader'
    with db.connect(data) as c, db.transaction(c):
        rows = list(c.execute('SELECT id, name, at FROM people'))
        if len(rows) >= MOST: raise ValueError(f'{MOST} readers are the most for now')
        if any(n.casefold() == name.casefold() for _, n, _ in rows): raise ValueError(f'{name} is a reader already')
        id = next(i for i in (plain, *(f'{plain}-{n}' for n in range(2, 9))) if i not in {'both', *(r[0] for r in rows)})   # the pages say `both` for the two of them
        c.execute('INSERT INTO people (id, name, at) VALUES (?,?,?)', (id, name, max([r[2] for r in rows], default=0) + 1))
    return id

def leave(data, person):
    """Takes a reader out who was added by mistake. Not one with anything on their shelf."""
    with db.connect(data) as c, db.transaction(c):
        if any(c.execute(f'SELECT 1 FROM {t} WHERE person=? LIMIT 1', (person,)).fetchone() for t in ('readers', 'marks')): raise ValueError('this reader has books on their shelf')
        c.execute('DELETE FROM settings WHERE person=?', (person,)); c.execute('DELETE FROM devices WHERE person=?', (person,)); c.execute('DELETE FROM people WHERE id=?', (person,))

def set_person(data, person, **fields):
    """user; None clears it. A Home Assistant user has one shelf, so taking one gives up the other."""
    if not fields or set(fields) - {'user'} or any(v is not None and not (isinstance(v, str) and 0 < len(v) <= 100) for v in fields.values()): raise ValueError('user')
    with db.connect(data) as c, db.transaction(c):
        if not c.execute('SELECT 1 FROM people WHERE id=?', (person,)).fetchone(): raise ValueError('no such reader')
        for name, value in fields.items():
            if name == 'user' and value: c.execute('UPDATE people SET user=NULL WHERE user=?', (value,))
            c.execute(f'UPDATE people SET {name}=? WHERE id=?', (value, person))

def ids(data): return [p['id'] for p in people(data)]

def _check(changes, settings, known):
    if not isinstance(changes, dict) or not isinstance(settings, dict): raise ValueError('changes and settings are objects')
    for item, fields in changes.items():
        if not KEY.match(item) or not isinstance(fields, dict): raise ValueError(f'bad series {item[:40]!r}')
        for field, value in fields.items():
            good = value is None or (value is True if field in known else field in FIELDS and FIELDS[field](value))
            if not good or field not in known and field not in FIELDS: raise ValueError(f'bad {field[:20]!r} for {item[:40]!r}')
    for name, value in settings.items():
        if name not in SETTINGS or not (value is None or SETTINGS[name](value)): raise ValueError(f'bad setting {name[:20]!r}')

def _write(c, person, changes, settings):
    now = db.now()
    for item, fields in changes.items():
        for field, value in fields.items():
            if field.startswith(BY):
                reader = field[len(BY):]
                if value: c.execute('INSERT OR IGNORE INTO readers VALUES (?,?,?)', (item, reader, now))
                else: c.execute('DELETE FROM readers WHERE item=? AND person=?', (item, reader))
                continue
            home = SHARED if field == 'in' else person
            if value is None: c.execute('DELETE FROM marks WHERE person=? AND item=? AND field=?', (home, item, field))
            else: c.execute('INSERT OR REPLACE INTO marks VALUES (?,?,?,?,?)', (home, item, field, db.text(value), now))
    for name, value in settings.items():
        if value is None: c.execute('DELETE FROM settings WHERE person=? AND name=?', (person, name))
        else: c.execute('INSERT OR REPLACE INTO settings VALUES (?,?,?,?)', (person, name, db.text(value), now))

def _readers(c):
    out = {}
    for item, person in c.execute('SELECT item, person FROM readers JOIN people ON id = person ORDER BY item, at, id'): out.setdefault(item, []).append(person)
    return out

def _state(c, person):
    overrides, latest = {}, None
    for item, field, value, at in c.execute(f"""SELECT item, field, value, updated_at FROM marks WHERE person IN (?, ?)
            UNION ALL SELECT item, '{BY}' || person, 'true', updated_at FROM readers ORDER BY 1, 2""", (person, SHARED)):
        overrides.setdefault(item, {})[field] = json.loads(value)
        latest = max(latest or at, at)
    settings = {n: json.loads(v) for n, v in c.execute('SELECT name, value FROM settings WHERE person=?', (person,))}
    return {'overrides': overrides, 'settings': settings, 'updatedAt': latest}

def state(data, person):
    """{overrides: {series or book: {field: value}}, settings, updatedAt} as one reader sees it."""
    with db.connect(data) as c: return _state(c, person)

def _lacking(before, after):
    """Whether something is now on a page that was made without it. What nobody had is on every page already."""
    return any(set(after.get(i, ())) - set(who) or not after.get(i) for i, who in before.items() if after.get(i) != who)

def change(data, person, changes, settings=None, themselves=False):
    """Apply {series or book: {field: value or None to clear}} in one go, all or nothing. Returns the new state.
    themselves: they may say only of themselves that they read something."""
    settings = settings or {}
    _check(changes, settings, {BY + p for p in ([person] if themselves else ids(data))})
    with db.connect(data) as c:
        with db.transaction(c):
            before = _readers(c); _write(c, person, changes, settings); outdated = _lacking(before, _readers(c))
        after = _state(c, person)
    fields = {f for fs in changes.values() for f in fs}
    if outdated or 'in' in fields: ask(data, REBUILD)
    if MOVES & fields or any(f.startswith(BY) for f in fields): ask(data, KINDLE)
    return after

def readers(data):
    """{series or book: [person, ...]} for what somebody said they read."""
    with db.connect(data) as c: return _readers(c)

def placements(data):
    """{asin: {s: series title, n: number, [first, last] or None}} for the single books somebody put into a series."""
    with db.connect(data) as c: return {i: json.loads(v) for i, v in c.execute("SELECT item, value FROM marks WHERE person=? AND field='in'", (SHARED,))}

# --- what the pages ask for, and how it goes ---
def signal(data, name): return Path(data) / SIGNALS / name
def ask(data, name, **what):
    # In one step, because the runner may be reading it; and a new file each time, because root's cannot be written to by the web process.
    path, now = signal(data, name), time.time_ns(); new = path.with_suffix(f'.{now}')
    new.write_text(json.dumps({**what, 'at': now}) if what else str(now)); db.give_to_owner(new); new.replace(path)

def ask_return(data, asin, sure): ask(data, RETURN, asin=asin, sure=sure)

def asked(data, name):
    path = signal(data, name)
    return path.read_text() if path.exists() else ''

def kindle(data, now=None):
    """{state: idle | waiting | running | done | failed, what: marks | books | return, at, text, new, returning, back} for the pages.
    returning: a book is to be given back; back: how the last one went, see returns.py."""
    now = now or time.time()
    doc = {'state': 'idle', 'what': 'marks', 'at': 0, 'text': '', 'new': 0, 'books_at': 0, 'back': None, 'done': {}, **db.read(data, 'now', {})}
    done = doc.pop('done')
    doc['returning'] = asked(data, RETURN) != done.get('return', '')
    if doc['state'] == 'running':
        if now - doc['at'] > 1800: doc.update(state='failed', text='The last update stopped halfway.', returning=False)
    elif doc['returning']: doc.update(state='waiting', what='return')
    elif asked(data, BOOKS) != done.get('books', ''): doc.update(state='waiting', what='books')
    elif asked(data, KINDLE) != done.get('marks', ''): doc.update(state='waiting', what='marks')
    return doc
