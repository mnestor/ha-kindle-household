"""A database from another copy of this app, put in the place of the one here. What was there is set aside, not lost."""
import datetime, json, re, shutil, sqlite3
from pathlib import Path
from . import db, marks

NEW = 'upload.db'
TABLES = {'people', 'readers', 'marks', 'settings', 'entries'}
KEPT = re.compile(r'shelves-before-(\d{8}-\d{6})(?:-\d+)?\.db')   # what was replaced, by when

def _columns(c):
    return {t: {r[1:4] + r[5:] for r in c.execute(f'PRAGMA table_info({t})')} for t in (*TABLES, 'devices')}

def _try(file):
    """On a copy, which is brought up to this version: whether everything in it can be read. A file that only looks right would break every shelf."""
    trial, usual = file.with_suffix('.trial'), sqlite3.connect(':memory:')
    shutil.copyfile(file, trial)
    try:
        usual.executescript(db.SCHEMA)
        with db.opened(trial) as c:
            if _columns(c) != _columns(usual) or c.execute('PRAGMA foreign_key_check').fetchone(): raise ValueError('This file is damaged.')
            for t in ('marks', 'settings', 'entries'):
                for value, in c.execute(f'SELECT value FROM {t}'): json.loads(value)
    finally: usual.close(); trial.unlink()

def check(file):
    """What is in it. Raises ValueError with what is wrong."""
    with open(file, 'rb') as f:
        if f.read(16) != b'SQLite format 3\0': raise ValueError('This is not a database of this app.')
    c = sqlite3.connect(f'file:{file}?mode=ro', uri=True)
    try:
        if c.execute('PRAGMA integrity_check').fetchone()[0] != 'ok': raise ValueError('This file is damaged.')
        has = set(c.execute('SELECT type, name FROM sqlite_master'))
        if not TABLES <= {name for kind, name in has if kind == 'table'} or {kind for kind, _ in has} & {'trigger', 'view'}: raise ValueError('This is not a database of this app.')
        if not 1 <= c.execute('PRAGMA user_version').fetchone()[0] <= db.VERSION: raise ValueError('This file comes from a newer version of the app. Update the app first.')
        names = [r[0] for r in c.execute('SELECT name FROM people ORDER BY at, id')]
        if not 1 <= len(names) <= marks.MOST: raise ValueError(f'This file has {len(names)} readers; it has to be one or two.')
        _try(file)
        return {'readers': names, 'marks': c.execute('SELECT (SELECT count(*) FROM marks) + (SELECT count(*) FROM readers)').fetchone()[0]}
    except (sqlite3.DatabaseError, json.JSONDecodeError): raise ValueError('This file is damaged.') from None
    finally: c.close()

def copies(data):
    """What was replaced here, the latest first."""
    found = [(m[1], f.name) for f in db.path(data).parent.iterdir() if (m := KEPT.fullmatch(f.name))]
    return [{'name': name, 'at': datetime.datetime.strptime(at, '%Y%m%d-%H%M%S').isoformat()} for at, name in sorted(found, reverse=True)]

def restore(data, name):
    if name not in {c['name'] for c in copies(data)}: raise ValueError('This copy is not there any more.')
    return take(data, db.path(data).with_name(name).read_bytes())

def take(data, body):
    """From the web process: keeps the file and asks for the swap, which waits until no job is running."""
    file = db.path(data).with_name(NEW); new = file.with_suffix('.part')
    new.write_bytes(body); new.chmod(0o600)
    try: found = check(new)
    except ValueError: new.unlink(); raise
    new.replace(file); marks.ask(data, marks.IMPORT)
    return found

def swap(data):
    file, place = db.path(data).with_name(NEW), db.path(data)
    if not file.exists(): return
    try: found = check(file)
    except ValueError: file.unlink(); raise   # or it would be tried again every second
    # What belongs to this installation and not to the books. The Home Assistant users have other ids in another one.
    kept = {n: db.read(data, n) for n in ('mail', 'options', 'accounts', 'schedule', 'ha_users')}; users = db.table(data, 'users')
    theirs = db.table(data, 'their_collections')
    before = {p['id']: p['user'] for p in marks.people(data)}
    if place.exists(): place.replace(place.with_name(f'shelves-before-{datetime.datetime.now():%Y%m%d-%H%M%S-%f}.db'))
    file.replace(place); db.give_to_owner(place)
    after = marks.ids(data)
    if list(before) and list(before) != after:   # the sign-ins are filed by reader, and would now be somebody else's
        kept['accounts'], theirs = {}, {}
        for f in Path(data).glob('device*.json'): f.replace(f.with_suffix('.old'))
    for p in after: marks.set_person(data, p, user=before.get(p))
    # Nor are the logins of over there: they would be offered here, and mean somebody else.
    with db.connect(data) as c: c.execute("DELETE FROM entries WHERE name IN ('users', 'ha_users')")
    # What was asked for over there is not asked for here.
    db.write(data, 'now', {'done': {'books': marks.asked(data, marks.BOOKS), 'marks': marks.asked(data, marks.KINDLE), 'return': marks.asked(data, marks.RETURN)}})
    for name, doc in kept.items():
        if doc is not None: db.write(data, name, doc)
    if users: db.put(data, 'users', users)
    if theirs: db.put(data, 'their_collections', theirs)
    db.write(data, 'imported', {'at': db.now(), **found})
    print(f"database replaced: {', '.join(found['readers'])}, {found['marks']} marks")
