"""The one database, DIR/marks/shelves.db. The web process can only open DIR/marks, so the sign-ins next to it stay out of its reach.

people, readers, marks and settings are what the household said (marks.py). entries is what Amazon, Hardcover and the
runs left: a document has one row, a table one row per key, so two programs filling the same cache keep each other's finds.
"""
import json, os, sqlite3, time
from contextlib import contextmanager
from pathlib import Path

NAME = 'shelves.db'
VERSION = 3
DOCUMENTS = {'library', 'devices', 'series', 'series_books', 'series_weekly', 'genre_reps', 'shared_series', 'device_names', 'amazon_names', 'device_accounts', 'device_books', 'their_devices', 'recommendations',
             'collections', 'changes', 'progress', 'last_sync', 'last_quick', 'last_return', 'places_full', 'now', 'schedule',
             'accounts', 'connect', 'imported', 'mail', 'hardcover', 'options', 'ha_users', 'physical_found'}
TABLES = {'covers', 'synopses', 'genres', 'hardcover_genres', 'series_pages', 'book_series', 'series_behind', 'hardcover_links', 'places', 'page_counts', 'notified', 'pages', 'elsewhere', 'users', 'their_collections', 'physical', 'oauth_clients', 'oauth_tokens'}

# No WAL: the whole database is one file, which can be copied, uploaded and restored as it is.
SCHEMA = '''
CREATE TABLE people (id TEXT PRIMARY KEY, name TEXT NOT NULL, at INTEGER NOT NULL, user TEXT) WITHOUT ROWID;
CREATE TABLE devices (id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people) WITHOUT ROWID;
CREATE TABLE readers (item TEXT NOT NULL, person TEXT NOT NULL REFERENCES people, updated_at TEXT NOT NULL, PRIMARY KEY (item, person)) WITHOUT ROWID;
CREATE TABLE marks (person TEXT NOT NULL, item TEXT NOT NULL, field TEXT NOT NULL, value TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY (person, item, field)) WITHOUT ROWID;
CREATE TABLE settings (person TEXT NOT NULL REFERENCES people, name TEXT NOT NULL, value TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY (person, name)) WITHOUT ROWID;
CREATE TABLE entries (name TEXT NOT NULL, key TEXT NOT NULL, value TEXT NOT NULL, updated_at TEXT NOT NULL, PRIMARY KEY (name, key)) WITHOUT ROWID;
'''
# devices: whose each Kindle, phone or tablet is.
# people.user: the Home Assistant user whose shelf it is.
# What each version added to the one before.
STEPS = {2: ['ALTER TABLE people ADD COLUMN user TEXT'],
         3: ['CREATE TABLE devices (id TEXT PRIMARY KEY, person TEXT NOT NULL REFERENCES people) WITHOUT ROWID',
             'INSERT INTO devices SELECT kindle, min(id) FROM people WHERE kindle IS NOT NULL GROUP BY kindle', 'ALTER TABLE people DROP COLUMN kindle']}

def path(data): return Path(data) / 'marks' / NAME
def give_to_owner(file):
    """The jobs run as root and the web process does not: what a job makes in its folder has to be the web process's too."""
    folder = Path(file).parent.stat()
    if os.geteuid() == 0 and Path(file).stat().st_uid != folder.st_uid: os.chown(file, folder.st_uid, folder.st_gid)
def now(): return time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())
def text(value): return json.dumps(value, ensure_ascii=False, separators=(',', ':'))

@contextmanager
def opened(file):
    os.close(os.open(file, os.O_CREAT | os.O_RDWR, 0o600))
    give_to_owner(file)
    c = sqlite3.connect(file, timeout=30, isolation_level=None)
    try:
        c.execute('PRAGMA foreign_keys = ON')
        if c.execute('PRAGMA user_version').fetchone()[0] < VERSION: _bring_up(c)
        yield c
    finally: c.close()

def connect(data): return opened(path(data))

@contextmanager
def transaction(c):
    c.execute('BEGIN IMMEDIATE')
    try: yield
    except BaseException: c.execute('ROLLBACK'); raise
    c.execute('COMMIT')

def _bring_up(c):
    with transaction(c):
        at = c.execute('PRAGMA user_version').fetchone()[0]   # again: another process may have got here first
        for statement in filter(str.strip, SCHEMA.split(';')) if not at else [s for v in range(at + 1, VERSION + 1) for s in STEPS[v]]: c.execute(statement)
        c.execute(f'PRAGMA user_version = {VERSION}')

def _known(name, names):
    if name not in names: raise KeyError(name)

def read(data, name, default=None):
    _known(name, DOCUMENTS)
    with connect(data) as c: row = c.execute("SELECT value FROM entries WHERE name=? AND key=''", (name,)).fetchone()
    return json.loads(row[0]) if row else default

def write(data, name, doc):
    _known(name, DOCUMENTS); _put(data, name, {'': doc})

def table(data, name):
    _known(name, TABLES)
    with connect(data) as c: return {k: json.loads(v) for k, v in c.execute('SELECT key, value FROM entries WHERE name=?', (name,))}

def keys(data, name):
    """Without reading what they hold, which can be a lot."""
    _known(name, TABLES)
    with connect(data) as c: return [k for k, in c.execute('SELECT key FROM entries WHERE name=? ORDER BY key', (name,))]

def put(data, name, changes):
    """Adds or replaces these keys. Give only what changed: the others may have been changed by somebody else."""
    _known(name, TABLES); _put(data, name, changes)

def drop(data, name, gone):
    """Takes these keys out."""
    _known(name, TABLES)
    with connect(data) as c, transaction(c): c.executemany('DELETE FROM entries WHERE name=? AND key=?', [(name, k) for k in gone])

def _put(data, name, changes):
    rows = [(name, k, text(v), now()) for k, v in changes.items()]
    with connect(data) as c, transaction(c): c.executemany('INSERT OR REPLACE INTO entries VALUES (?,?,?,?)', rows)
