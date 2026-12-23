"""Keep the Kindle collections in line with the marks: per reader one, and one each for what they dropped, paused and hid.
A Kindle shows only the collections of the account it belongs to, so every connected account gets all of them.

  shelves collections                     say what would change, send nothing
  shelves collections --apply --limit 5   change five books
  shelves collections --apply             change everything; from then on every weekly run does it

  --take-over Ann   use the collection of that name that is already there, instead of stopping at it (first account only)

There is no official way to do this. These are the requests Amazon's own Content and Devices page makes
(recorded 2026-12-22). Kept are the ids of the collections made or taken over; no other one is touched.
"""
import collections, datetime, re, time
from . import accounts, amazon, db, marks, places as reading

BROKEN, BATCH = 'collections-broken.txt', 10
ROUNDS = 3   # Amazon says yes to books added to a collection it has just made, and then loses them
RETRY = datetime.timedelta(days=30)   # for a book Amazon refused

AWAY = ('dropped', 'paused', 'hidden')

class NameTaken(RuntimeError):
    def __init__(self, data, person, names):
        owner = next(p['name'] for p in marks.people(data) if p['id'] == (person or marks.ids(data)[0]))
        super().__init__(f"The Amazon account of {owner} already has a collection called {' and '.join(f'“{n}”' for n in names)} that this app did not make or has lost track of. Rename or delete it at Amazon: the link is in Settings, under Pages at Amazon.")

def trouble(data):
    """What was wrong the last time, a sentence for each account: for the shelf, Settings and Home Assistant."""
    note = data / BROKEN
    if not note.exists() or db.read(data, 'options', {}).get('collections') is False: return []
    says = {'NameTaken': '{2}', 'NotSignedIn': 'The Kindle collections of {0} wait until their Amazon account is connected again, in Settings.'}
    found = [m.groups() for line in note.read_text().splitlines() if (m := re.match(r'\S+ (.+?): (\w+): (.*)', line))]
    return [says.get(kind, 'The Kindle collections in the Amazon account of {0} could not be updated. The log of the app says why.').format(name, kind, what) for name, kind, what in found]

def places(data):
    """{asin: names of the collections it belongs in}, without the books nobody said anything about. None for one that was
    only ignored, so it leaves the collection of somebody who had it."""
    readers, pages, out = marks.readers(data), db.table(data, 'pages'), {}
    for person in marks.people(data):
        reader, doc = person['id'], pages[person['id']]
        marked = marks.state(data, reader)['overrides']
        rows = [(s['k'], s, [b['a'] for b in s['books']]) for s in doc['series']]
        rows += [(b['a'], b, [b['a'], *b.get('also', [])]) for b in doc['standalone']]
        for key, row, asins in rows:
            mark = marked.get(key) or {}
            who = {p for k in (key, *asins) for p in readers.get(k, ())}
            if not who and not mark.get('ignored') and not mark.get('hidden'): continue
            state = 'hidden' if mark.get('hidden') else mark.get('status')
            name = person['name'] + (f' {state}' if state in AWAY else '')
            for a in asins: out.setdefault(a, set()).update({name} if reader in who else ())
    return out

def is_main(name): return not name.endswith(AWAY)

def compare(items, wanted, ids, skip=(), back=()):
    """[(verb, collection, asin)], adding first, so a book that moves is never in neither."""
    add, remove = [], []
    items = {i['a']: i for i in sorted(items, key=lambda i: i['st'] == 'Active')}.values()   # Amazon lists some books twice
    for i in items:
        want = wanted.get(i['a'])
        if want is None: continue   # not filed: whoever put it in a collection knows better
        have = {n for n, id in ids.items() if id in i.get('col', {})}
        # The main collections do without returned loans, other than those in back, which were in one: there are about
        # a thousand, and a collection may hold no more than 999.
        add += [('add', n, i['a']) for n in sorted(want - have) if (n, i['a']) not in skip and (i['st'] == 'Active' or not is_main(n) or i['a'] in back)]
        remove += [('remove', n, i['a']) for n in sorted(have - want)]
    return add + remove

# person: whose account, or None for the first one, which the library comes from.
def load(data, person=None):
    kept = db.table(data, 'their_collections').get(person) if person else db.read(data, 'collections')
    return {'ids': {}, 'refused': [], 'weekly': False, 'main': [], 'back': [], **(kept or {})}

def save(data, saved, person=None):
    if person: db.put(data, 'their_collections', {person: saved})
    else: db.write(data, 'collections', saved)

def forget(data, person=None):
    """For another account in the place of the one before, which has none of these."""
    save(data, {'weekly': load(data, person)['weekly']}, person)

def wanted(data):
    """Whether they follow the marks: as Settings says, else whether they did before there was a switch for it."""
    return db.read(data, 'options', {}).get('collections', load(data)['weekly'])

def look(items, saved):
    """Amazon takes a returned book out of every collection (seen 2026-12-23). Those that were in a main one go in again."""
    if not any('col' in i for i in items): return   # an answer without collections says nothing about them
    ours = {id for n, id in saved['ids'].items() if is_main(n)}
    main = {i['a'] for i in items if ours & set(i.get('col', {}))}
    held = {i['a'] for i in items if i['st'] == 'Active'}
    listed = {i['a'] for i in items}
    saved['back'] = sorted(set(saved['back']) | (set(saved['main']) - main - held) & listed)
    saved['main'] = sorted(main)

def returned(data, item):
    """Notes that a book was given back. Whether a collection has to get it again."""
    saved = load(data); ours = set(saved['ids'].values()) & set(item.get('col', {}))
    if not ours: return False
    if ours & {id for n, id in saved['ids'].items() if is_main(n)}: saved['back'] = sorted({*saved['back'], item['a']}); save(data, saved)
    item['col'] = {id: n for id, n in item['col'].items() if id not in ours}
    return True

def apply(account, todo, saved, save, title, works, log):
    """Returns the names Amazon says are taken. A collection without books is on no list, so it cannot be known before."""
    today = datetime.date.today().isoformat()
    groups = collections.OrderedDict()
    for verb, name, asin in todo: groups.setdefault((verb, name), []).append(asin)
    new = list(dict.fromkeys(name for _, name in groups if name not in saved['ids']))
    clash = []
    for name in new:
        try: saved['ids'][name] = account.create(name); save()
        except amazon.Refused as e:
            if 'DUPLICATE_COLLECTION_NAME' not in str(e): raise
            clash.append(name); continue
        log(f'made the collection “{name}”')
    if new: time.sleep(8 * amazon.CHANGE_PAUSE)
    for (verb, name), asins in groups.items():
        if name in clash: continue
        done = 0
        for at in range(0, len(asins), BATCH):
            refused = account.change_most(verb, saved['ids'][name], asins[at:at + BATCH], name in works)
            works.add(name); done += len(asins[at:at + BATCH]) - len(refused)
            for a in refused: log(f'Amazon refused to {verb} {title[a]} ({name})')
            if refused and verb == 'add': saved['refused'] += [[name, a, today] for a in refused]; save()
        log(f"{'added' if verb == 'add' else 'took'} {done} {'to' if verb == 'add' else 'out of'} “{name}”")
    return clash

def take_over(name, items, saved):
    found = {id for i in items for id, n in i.get('col', {}).items() if n.casefold() == name.casefold()}
    if len(found) != 1: raise RuntimeError(f'{len(found)} of your collections with a book in them are called {name}; it has to be one')
    [saved['ids'][name]] = found
    saved.setdefault('before', {})[name] = sorted({i['a'] for i in items if found & set(i.get('col', {}))})

def missing(items, todo, ids):
    held = {(i['a'], id) for i in items for id in i.get('col', {})}
    return [t for t in todo if ((t[2], ids[t[1]]) in held) != (t[0] == 'add')]

def run(data, session, log, person=None, apply_all=False, limit=None, weekly=False, known=False, take=()):
    saved = load(data, person); keep = lambda: save(data, saved, person)
    def read():
        doc = amazon.content(session, db.read(data, 'device_names', {}))
        if not person and any('col' in i for i in doc['own']): db.write(data, 'devices', doc)   # the pages are about the first account
        look(doc['own'], saved)
        return doc['own']
    seen = db.read(data, 'devices', {'own': []})['own'] if known and not person else []
    items = seen if any('col' in i for i in seen) else read()
    if person and not items: return log('this account lists no books')
    # Whether Amazon leaves them out for an account that never had one is not known, so there it is no reason to stop.
    if not any('col' in i for i in items) and (saved['ids'] or not person): raise RuntimeError('Amazon no longer says which collections a book is in')
    firsts = set(load(data)['ids'].values()) - set(saved['ids'].values())
    if person and any(firsts & set(i.get('col', {})) for i in items): return log('this is the same account as the first one')
    title = {i['a']: i['t'] for i in items}
    for name in take:
        if name not in saved['ids']: take_over(name, items, saved)
    look(items, saved)
    others = collections.Counter(n for i in items for id, n in i.get('col', {}).items() if id not in saved['ids'].values())
    if others: log('left alone, as this app did not make them:', ', '.join(f'{n} ({c})' for n, c in others.most_common()))
    recent = (datetime.date.today() - RETRY).isoformat()
    saved['refused'] = [r for r in saved['refused'] if r[2] > recent]
    todo = compare(items, places(data), saved['ids'], {(n, a) for n, a, _ in saved['refused']}, saved['back'])
    taken = {n.casefold() for n in others}
    twins = sorted({n for _, n, _ in todo if n not in saved['ids'] and n.casefold() in taken})
    if twins: raise NameTaken(data, person, twins)
    log(', '.join(f"{'add' if verb == 'add' else 'take'} {n} {'to' if verb == 'add' else 'out of'} “{name}”" for (verb, name), n in collections.Counter(t[:2] for t in todo).items()) or 'nothing to change')
    now = todo[:limit]
    if limit or not (apply_all or weekly):
        for verb, name, asin in now: log(f'  {verb:6} {name:14} {title[asin]}')
    if not (apply_all or weekly): return log('nothing was sent; --apply does it')
    works = {n for n, id in saved['ids'].items() if any(id in i.get('col', {}) for i in items)}
    left, clash = now, []
    for _ in range(ROUNDS):
        if not left: break
        clash += apply(amazon.Account(session), left, saved, keep, title, works, log)
        now, left = ([t for t in some if t[1] not in clash] for some in (now, left))
        if not left: break
        time.sleep(4 * amazon.CHANGE_PAUSE)
        refused = {(n, a) for n, a, _ in saved['refused']}
        left = [t for t in missing(read(), left, saved['ids']) if t[1:] not in refused]
        log(f'checked at Amazon: {len(now) - len(left)} of {len(now)} changes were made')
    if len(now) > 1 and left == now: raise RuntimeError(f'Amazon said yes to {len(now)} changes and made none of them')
    for verb, name, asin in left: log(f'  not done: {verb} {name} {title[asin]}')
    if not limit and not saved['weekly']:
        saved['weekly'] = True; log('from now on this runs after every weekly sync')
    keep()
    if clash: raise NameTaken(data, person, clash)

def update(data, log=amazon.log, take=(), **how):
    """Every connected account, each on its own. 0, or 1 with the trouble noted for the weekly mail."""
    if how.get('weekly') and not wanted(data): log('Kindle collections: switched off in Settings'); return 0
    note, broken, apps = data / BROKEN, [], reading.apps(data)
    for at, p in enumerate(marks.people(data)):
        if at and p['id'] not in apps: continue
        tell = lambda *a, who=p['name']: log(f'Kindle collections, {who}:', *a)
        try:
            if at: run(data, amazon.Session(data, apps[p['id']]), tell, p['id'], **how)
            else: run(data, amazon.Session(data), tell, take=take, **how)
        except Exception as e:
            tell('NOT FINISHED.', e); broken.append(f"{datetime.date.today()} {p['name']}: {type(e).__name__}: {e}\n")
            if isinstance(e, amazon.NotSignedIn): accounts.note(data, p['id'], False, str(e)[:200])
    if broken: note.write_text(''.join(broken)); return 1
    note.unlink(missing_ok=True)
    return 0
