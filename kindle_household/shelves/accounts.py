"""Whose Amazon sign-in works: {person: {ok, checked, why, name, device}}. The sign-ins themselves are files only the jobs can read (places.app)."""
from . import db, marks

def shared(data):
    """Whether the readers use one Amazon account. It has one reading place and one read mark per book and does not say
    whose they are, so then neither is read or shown."""
    return bool(db.read(data, 'options', {}).get('shared')) and len(marks.ids(data)) > 1

def load(data):
    """While all use one account only the first reader's counts, whatever the others had connected before."""
    known = db.read(data, 'accounts', {})
    return known if not shared(data) else {p: a for p, a in known.items() if p == marks.ids(data)[0]}

def note(data, person, ok, why='', **more):
    known = load(data)
    known[person] = {**known.get(person, {}), 'ok': ok, 'why': why, 'checked': db.now(), **more}
    db.write(data, 'accounts', known)
