"""A database from another copy of this app, put in the place of the one here. What was there is set aside, not lost."""
import datetime, sqlite3
from pathlib import Path
from . import db, marks

NEW = 'upload.db'
TABLES = {'people', 'readers', 'marks', 'settings', 'entries'}

def check(file):
    """What is in it. Raises ValueError with what is wrong."""
    with open(file, 'rb') as f:
        if f.read(16) != b'SQLite format 3\0': raise ValueError('This is not a database of this app.')
    c = sqlite3.connect(f'file:{file}?mode=ro', uri=True)
    try:
        if c.execute('PRAGMA integrity_check').fetchone()[0] != 'ok': raise ValueError('This file is damaged.')
        if not TABLES <= {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'")}: raise ValueError('This is not a database of this app.')
        if not 1 <= c.execute('PRAGMA user_version').fetchone()[0] <= db.VERSION: raise ValueError('This file comes from a newer version of the app. Update the app first.')
        names = [r[0] for r in c.execute('SELECT name FROM people ORDER BY at, id')]
        if not 1 <= len(names) <= marks.MOST: raise ValueError(f'This file has {len(names)} readers; it has to be one or two.')
        return {'readers': names, 'marks': c.execute('SELECT (SELECT count(*) FROM marks) + (SELECT count(*) FROM readers)').fetchone()[0]}
    except sqlite3.DatabaseError: raise ValueError('This file is damaged.') from None
    finally: c.close()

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
    found = check(file)
    # What belongs to this installation and not to the books. The Home Assistant users have other ids in another one.
    kept = {n: db.read(data, n) for n in ('mail', 'options', 'accounts', 'schedule', 'ha_users')}; users = db.table(data, 'users')
    theirs = db.table(data, 'their_collections')
    before = {p['id']: p['user'] for p in marks.people(data)}
    if place.exists(): place.replace(place.with_name(f'shelves-before-{datetime.datetime.now():%Y%m%d-%H%M%S}.db'))
    file.replace(place); db.give_to_owner(place)
    after = marks.ids(data)
    if list(before) and list(before) != after:   # the sign-ins are filed by reader, and would now be somebody else's
        kept['accounts'], theirs = {}, {}
        for f in Path(data).glob('device*.json'): f.replace(f.with_suffix('.old'))
    for p in after: marks.set_person(data, p, user=before.get(p))
    # What was asked for over there is not asked for here.
    db.write(data, 'now', {'done': {'books': marks.asked(data, marks.BOOKS), 'marks': marks.asked(data, marks.KINDLE), 'return': marks.asked(data, marks.RETURN)}})
    for name, doc in kept.items():
        if doc is not None: db.write(data, name, doc)
    if users: db.put(data, 'users', users)
    if theirs: db.put(data, 'their_collections', theirs)
    db.write(data, 'imported', {'at': db.now(), **found})
    print(f"database replaced: {', '.join(found['readers'])}, {found['marks']} marks")
