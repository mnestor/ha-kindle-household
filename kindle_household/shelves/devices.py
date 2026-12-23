"""The Kindles, phones and tablets: what Amazon calls them, whose they are, and what that says about the books on them.

Every connected account only knows its own, so a device is that reader's until somebody says otherwise in Settings.
"""
import html, json
from . import accounts, amazon, db, marks, places
from .amazon import log

def names(rows, known):
    """{device: name}. A row has several numbers; the one the books are listed under is the one we know."""
    found = {next((v for v in r.values() if isinstance(v, str) and v in known), None): r.get('deviceAccountName') for r in rows}
    return {id: html.unescape(name).strip() for id, name in found.items() if id and isinstance(name, str) and name.strip()}

def books(data):
    """What is on which device, by every connected account. One that is in two of them comes twice."""
    theirs = {} if accounts.shared(data) else db.read(data, 'their_devices', {})   # left from an account that is no longer connected
    return [*(db.read(data, 'devices') or {'own': []})['own'], *(i for own in theirs.values() for i in own)]

def read(data, person, file):
    """The first account lists what another one bought and shares, but not that it is on their device."""
    try: own = amazon.content(amazon.Session(data, file), {})['own']
    except (amazon.NotSignedIn, OSError, ValueError, RuntimeError) as e: log('books on devices:', type(e).__name__, 'for', person); return
    db.write(data, 'their_devices', {**db.read(data, 'their_devices', {}), person: [{k: i[k] for k in ('a', 't', 'dev')} for i in own if i['dev']]})

def update(data):
    owners = {}
    for person, file in places.apps(data).items():
        if person != marks.ids(data)[0]: read(data, person, file)
        known = {d for i in books(data) for d in i['dev']}
        # Only a label is lost when this fails, so the next account and the next step go on.
        try: rows = amazon.Account(amazon.Session(data, file)).devices()
        except (amazon.NotSignedIn, amazon.Refused, OSError, ValueError) as e: log('device names:', type(e).__name__, 'for', person); continue
        found = names(rows, known)
        db.write(data, 'amazon_names', {**db.read(data, 'amazon_names', {}), **found})
        for id in found: owners.setdefault(id, set()).add(person)
        log(f'devices: {person} has {len(rows)} at Amazon, {len(found)} of them with books on them')
        if rows and not found: log('  each has:', ', '.join(sorted({k for r in rows for k in r})))   # never what is in them
    if not accounts.shared(data): give(data, {id: who.pop() for id, who in owners.items() if len(who) == 1})

def give(data, owners):
    """owners: {device: whose account it is in}. Only the first time it is seen: later, one without an owner was chosen to be."""
    seen, chosen = db.read(data, 'device_accounts', {}), marks.devices(data)
    for id, person in owners.items():
        if id not in seen and id not in chosen: marks.give_device(data, id, person)
    if owners.keys() - seen.keys(): db.write(data, 'device_accounts', {**seen, **owners})

def file(data):
    """Puts what is on somebody's device on their shelf, as most books only get there when somebody sends them.
    Each book once per reader, so whatever they say about it afterwards stands."""
    whose, library, done = marks.devices(data), db.read(data, 'series', {'series': [], 'standalone': []}), db.read(data, 'device_books', {})
    rows = {b['a']: (s['k'], [b['a'] for b in s['books']]) for s in library['series'] for b in s['books']}
    rows |= {b['a']: (b['a'], []) for b in library['standalone']}
    shared, new = {i['a'] for i in (db.read(data, 'devices') or {'own': []})['own'] if i.get('ot') == 'Sharing'}, {}
    for i in books(data):
        if i['a'] not in rows and i['a'] not in shared: continue   # not in the library, or not yet
        for person in {whose[d] for d in i['dev'] if d in whose}:
            if i['a'] not in done.get(person, ()) and i['a'] not in new.setdefault(person, []): new[person].append(i['a'])
    new = {p: asins for p, asins in new.items() if asins}
    for person, asins in new.items():
        said, take = marks.state(data, person)['overrides'], {}
        for a in asins:
            key, others = rows.get(a, (a, []))
            fields = [said.get(k, {}) for k in {key, a, *others}]
            if not any(f.get(marks.BY + person) or f.get('ignored') or f.get('hidden') for f in fields): take[key] = {marks.BY + person: True}
        if take: marks.change(data, person, take, themselves=True)
        log(f'on a device of {person}: {len(asins)} books not seen there before, {len(take)} series and books put on their shelf')
    if new: db.write(data, 'device_books', {**done, **{p: sorted({*done.get(p, ()), *asins}) for p, asins in new.items()}})
