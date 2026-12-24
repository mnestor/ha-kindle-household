"""Where everybody is in their books, from the service that keeps a person's Kindles in step.

The library is shared through an Amazon household, but a reading place belongs to the account the Kindle is registered
to. So each person needs a Kindle app of their own here: device.json is the first person's, device-<id>.json the others'
(connect.py). Without one nothing is asked for them.

Every run asks about the books on loan and those read lately; once a week about everything somebody holds and has not
read. One request per book, signed as that app. Amazon gives a location but not how long the book is. That is worked out
from its page count and from how many locations a page had in finished books of the same series. Every place is kept
with the day it was seen, also when Amazon forgets it.
"""
import datetime, statistics, time, urllib.error
from pathlib import Path
from . import accounts, away, db, marks

BROKEN = 'places-broken.txt'
REFUSALS = 5   # in a row from the start: then it is the sign-in, not the books
PAUSE = .5
PAGES = 40   # book pages read per run; the rest follow the next day
LATELY, WEEK, MISS = (datetime.timedelta(days=n) for n in (30, 7, 30))
A_PAGE, ODD = 13.4, (8, 25)   # locations a page: the middle of 20 finished books in December 2026, and what is not believable
OF_A_SERIES = 2   # finished books that tell how long a page is in a series

def app(data, person, first):
    """The sign-in of somebody's own Kindle app. The first person's is also the one the library is read with."""
    return Path(data) / ('device.json' if person == first else f'device-{person}.json')

def apps(data):
    """{person: file} of everybody with an account of their own here."""
    ids = marks.ids(data)[:1 if accounts.shared(data) else None]
    return {p: app(data, p, ids[0]) for p in ids if app(data, p, ids[0]).exists()}

def drop_unused(data):
    """Once one account is shared, the sign-ins of the other readers have no use left."""
    if not accounts.shared(data): return
    for p in marks.ids(data)[1:]:
        file = app(data, p, None)
        if file.exists(): file.unlink(); db.put(data, 'their_collections', {p: {}})
    db.write(data, 'accounts', accounts.load(data))   # or they would be shown as connected when everybody has their own again

def load(data, person):
    """{asin: [[day, location], ...]}. Everybody has their own place in a book they share."""
    return {k.split('/', 1)[1]: seen for k, seen in db.table(data, 'places').items() if k.startswith(f'{person}/')}

def keep(data, person, seen): db.put(data, 'places', {f'{person}/{a}': s for a, s in seen.items()})

def due(data, person, today):
    last = (db.read(data, 'places_full') or {}).get(person)
    return not last or today - datetime.date.fromisoformat(last) >= WEEK

def _rows(doc, readers, person, first):
    """(key, row, books, whose read flags). The flags come from the first person's account, so in what they read too they are theirs."""
    for key, row, books in [(s['k'], s, s['books']) for s in doc['series']] + [(b['a'], b, [{**b, 'a': a} for a in (b['a'], *b.get('also', []))]) for b in doc['standalone']]:
        who = readers.get(key) or row.get('by', ())
        yield key, who, books, first if first in who else person

def wanted(data, person, known, all_books, today):
    """What to ask about, newest first, and the finished books that tell how long a page is."""
    first = marks.ids(data)[0]
    own = {i['a']: i for i in db.read(data, 'devices')['own']}
    marked = marks.state(data, person)['overrides']
    lately = (today - LATELY).isoformat()
    now, finished = [], []
    for key, who, books, flags in _rows(db.table(data, 'pages')[person], marks.readers(data), person, first):
        mark = marked.get(key) or {}
        if person not in who or away.of(mark, away.NOTHING_NEXT): continue
        books = sorted((b for b in books if b['a'] in own), key=lambda b: (b.get('p') or 0, b.get('d') or ''))
        read = [b for b in books if flags == person and own[b['a']]['rs'] == 'READ']
        open_ = [b for b in books if b not in read]
        # What the other account shares is not on the first person's devices; for its owner it is a book they bought.
        held = [b for b in open_ if own[b['a']]['st'] == 'Active' and (person != first or own[b['a']]['ot'] != 'Sharing')]
        ask = [b for b in held if all_books or own[b['a']]['ot'] not in ('Purchase', 'Sharing') or len(known.get(b['a'], [])) > 1 and known[b['a']][-1][0] >= lately]
        if all_books and mark.get('status') == 'paused' and open_ and open_[-1] not in ask: ask.append(open_[-1])   # given back, but to go on with some day
        now += ask
        if ask: finished += [b['a'] for b in read[-OF_A_SERIES:] if b['a'] not in known]
    return [b['a'] for b in sorted(now, key=lambda b: b.get('d') or '', reverse=True)] + finished

def note(known, asin, at, today):
    """Whether that is news. One place a day is kept, but never the first one overwritten."""
    seen = known.setdefault(asin, [])
    if at is None or seen and seen[-1][1] == at: return False
    if len(seen) > 1 and seen[-1][0] == today.isoformat(): seen.pop()
    seen.append([today.isoformat(), at])
    return True

def _ask(amazon, asked, pause):
    """Yields (asin, place). An account may not get to see a book of the other one, which must not cost it all the rest."""
    answered, refused = 0, []
    for a in asked:
        try: at = amazon.place(a)
        except urllib.error.HTTPError as e:
            if e.code >= 500: raise
            refused.append(a)
            if not answered and len(refused) >= min(REFUSALS, len(asked)): raise
        else: answered += 1; yield a, at
        time.sleep(pause)

def run(data, person, amazon, all_books, today=None, log=print, pause=PAUSE):
    today = today or datetime.date.today()
    known = load(data, person)
    asked, got, moved = wanted(data, person, known, all_books, today), 0, 0
    for a, at in _ask(amazon, asked, pause):
        got += 1; new, news = a not in known, note(known, a, at, today)
        if new or news: keep(data, person, {a: known[a]})   # a book never opened too, or it is asked about every day
        moved += news
    old, pages = (today - MISS).isoformat(), db.table(data, 'page_counts')
    read = [a for a in asked if known.get(a) and not (pages.get(a) and (pages[a]['n'] or pages[a]['at'] > old))][:PAGES]
    for a in read:
        db.put(data, 'page_counts', {a: {'n': amazon.length(a), 'at': today.isoformat()}}); time.sleep(pause)
    if all_books: db.write(data, 'places_full', {**(db.read(data, 'places_full') or {}), person: today.isoformat()})
    log(f'reading places of {person}: asked Amazon about {len(asked)} books, {moved} moved, {len(asked) - got} refused; looked up the length of {len(read)} books')
    return moved + len(read)

def shown(data, person, doc=None):
    """{asin: {l: location, d: day it last moved, pc: percent, sure: 1 when the series told how long a page is}}. doc: the person's page."""
    if accounts.shared(data): return {}
    ids = marks.ids(data); first = ids[0]
    doc = doc or db.table(data, 'pages')[person]
    known, pages = {p: load(data, p) for p in {first, person}}, db.table(data, 'page_counts')
    own = {i['a']: i for i in db.read(data, 'devices')['own']}
    count = lambda a: (pages.get(a) or {}).get('n')
    a_page = {}   # how long a page is belongs to the book, so whoever finished it tells
    for _, _, books, flags in _rows(doc, marks.readers(data), person, first):
        for a in (b['a'] for b in books):
            if known[flags].get(a) and count(a) and (own.get(a) or {}).get('rs') == 'READ': a_page[a] = known[flags][a][-1][1] / count(a)
    a_page = {a: r for a, r in a_page.items() if ODD[0] < r < ODD[1]}   # opened again at the front, for one
    usual = statistics.median(a_page.values()) if a_page else A_PAGE
    groups = [[b['a'] for b in s['books']] for s in doc['series']]
    of_series = {a: statistics.median(told) for g in groups if (told := [a_page[a] for a in g if a in a_page]) for a in g}
    out = {}
    for a, seen in known[person].items():
        if not seen: continue
        out[a] = {'l': seen[-1][1], **({'d': seen[-1][0]} if len(seen) > 1 else {})}
        if count(a): out[a].update(pc=min(99, round(100 * seen[-1][1] / (count(a) * of_series.get(a, usual)))), **({'sure': 1} if a in of_series else {}))
    return out

def update(data, open_app, all_books=None, log=print, pause=PAUSE):
    """Everybody's places. all_books: also the books not on loan; None is once a week. 0, or 1 with the trouble noted for the weekly mail."""
    note, trouble = Path(data) / BROKEN, []
    if accounts.shared(data): log('reading places: not read, because the readers share one Amazon account')
    for person, file in ({} if accounts.shared(data) else apps(data)).items():
        try: run(data, person, open_app(file), due(data, person, datetime.date.today()) if all_books is None else all_books, log=log, pause=pause); accounts.note(data, person, True)
        except Exception as e:   # the others still count
            log(f'reading places of {person}: failed:', type(e).__name__, e)
            if isinstance(e, urllib.error.HTTPError) and e.code in (401, 403): accounts.note(data, person, False, 'Amazon refused the connected Kindle app.')
            trouble.append(f'{datetime.date.today()} {person}: {type(e).__name__}: {e}\n')
    if trouble: note.write_text(''.join(trouble)); return 1
    note.unlink(missing_ok=True)
    return 0
