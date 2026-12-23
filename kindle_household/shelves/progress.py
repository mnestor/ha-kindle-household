"""How far the weekly look at Amazon is, for the pages: they are open from the start and fill in while it goes on.

stage: library (what there is), series (what comes next in each), genres, extras (covers, synopses, suggestions).
drawn: when the shelves were last made from it, so a page knows when to fetch its data again. at: when it ended.
"""
import time
from . import accounts, db, marks

def _say(data, **news): db.write(data, 'progress', {**db.read(data, 'progress', {}), **news})

def going(data): return db.read(data, 'progress', {}).get('state') == 'running'

def ended_once(data):
    """Whether any weekly look has come to its end. A shelf alone does not say so: it is there from the first minutes."""
    return bool(db.read(data, 'series_weekly'))

def start(data): _say(data, state='running', stage='library', done=0, total=0, first=not ended_once(data), why='')

def at(data, stage, done=0, total=0):
    """Says nothing in a run that was started by hand and has nobody waiting for it."""
    if going(data): _say(data, stage=stage, done=done, total=total)

def drew(data): _say(data, drawn=time.time())
def done(data): _say(data, state='done', drawn=time.time(), at=time.time())
def failed(data, why):
    """why: signin or broken."""
    _say(data, state='failed', why=why, at=time.time())

def reconnected(data):
    if db.read(data, 'progress', {}).get('why') == 'signin': _say(data, state='idle', why='')

def again(data):
    """Once more after a first look that broke. Any other time there is a shelf, and the next one has its day."""
    now = show(data)
    if now['first'] and (now['state'], now['why']) == ('failed', 'broken'): start(data); marks.ask(data, marks.FULL)

def show(data):
    doc = {'state': 'idle', 'stage': 'library', 'done': 0, 'total': 0, 'first': False, 'why': '', 'drawn': 0, 'at': 0, **db.read(data, 'progress', {})}
    if doc['state'] != 'idle' or db.keys(data, 'pages'): return doc
    [first] = marks.ids(data)[:1] or [None]
    # The app starts reading within a second or so of an account being connected; until then a page may already be open.
    return {**doc, 'state': 'running', 'first': True} if accounts.load(data).get(first, {}).get('ok') else doc
