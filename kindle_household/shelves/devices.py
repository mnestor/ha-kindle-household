"""What Amazon calls the Kindles, phones and tablets. Every connected account only knows its own.

The names are labels in Settings and nothing else: whose a device is, is chosen there.
"""
import html, json
from . import amazon, db, places
from .amazon import log

def names(rows, known):
    """{device: name}. A row has several numbers; the one the books are listed under is the one we know."""
    found = {next((v for v in r.values() if isinstance(v, str) and v in known), None): r.get('deviceAccountName') for r in rows}
    return {id: html.unescape(name).strip() for id, name in found.items() if id and isinstance(name, str) and name.strip()}

def update(data):
    known = {d for i in (db.read(data, 'devices') or {'own': []})['own'] for d in i['dev']}
    for person, file in places.apps(data).items():
        # Only a label is lost when this fails, so the next account and the next step go on.
        try: rows = amazon.Account(amazon.Session(data, file)).devices()
        except (amazon.NotSignedIn, amazon.Refused, OSError, ValueError) as e: log('device names:', type(e).__name__, 'for', person); continue
        found = names(rows, known)
        db.write(data, 'amazon_names', {**db.read(data, 'amazon_names', {}), **found})
        log(f'device names: {len(found)} of the {len(rows)} devices of {person} have books here')
        if rows and not found: log('  each has:', ', '.join(sorted({k for r in rows for k in r})))   # never what is in them
