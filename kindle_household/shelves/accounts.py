"""Whose Amazon sign-in works: {person: {ok, checked, why, name, device}}. The sign-ins themselves are files only the jobs can read (places.app)."""
from . import db

def load(data): return db.read(data, 'accounts', {})

def note(data, person, ok, why='', **more):
    known = load(data)
    known[person] = {**known.get(person, {}), 'ok': ok, 'why': why, 'checked': db.now(), **more}
    db.write(data, 'accounts', known)
