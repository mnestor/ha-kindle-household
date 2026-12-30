"""The library as Amazon has it now: what is in it, who has which book, what is announced, and what changed since last time.
Which books form a series is worked out in series.py, and each reader's page in shelf.py.
"""
import datetime, json, re, time, traceback
from . import amazon, db, progress, series, shelf
from .amazon import log

EVERY = 120   # seconds between two times the shelves are made while a sync goes on

def compact_library(lib, flat, series_data):
    def bk(n):
        p = n.get('product') or {}
        sv = ((p.get('bookSeries') or {}).get('singleBookView') or {}).get('series')
        return {'a': n['asin'], 't': (p.get('title') or {}).get('displayString'),
                'au': ', '.join(c['name'] for c in ((p.get('byLine') or {}).get('contributors') or [])) or None,
                'b': ((p.get('bindingInformation') or {}).get('binding') or {}).get('displayString'),
                'ty': '|'.join(n.get('relationshipSubType') or []), 'act': bool(n.get('activeBorrow')),
                'd': datetime.datetime.fromtimestamp(int(n['relationshipCreationDate']) / 1000, datetime.timezone.utc).strftime('%Y-%m-%d'),
                's': sv['title'] if sv else None, 'p': sv['position'] if sv else None, 'n': sv['numberOfBooks'] if sv else None}
    flatb = [bk(n) for n in flat]
    by = {b['a']: b for b in flatb}
    st = lambda b: 'A' if b['act'] else ('R' if 'KindleUnlimited' in b['ty'] else ('P' if 'Purchase' in b['ty'] else 'O'))
    def bd(b):
        if not b['b']: return '?'
        return 'K' if re.search('kindle', b['b'], re.I) else ('A' if re.search('audible|audio', b['b'], re.I) else ('H' if re.search('hardcover|paperback|mass|print', b['b'], re.I) else '?'))
    def short(t, sname):
        if not t: return t
        x = re.sub(r'\s*\([^()]*?Book\s+[\d.]+\)\s*$', '', t, flags=re.I)
        if sname: x = re.sub(r'\s*\(' + re.escape(sname) + r'[^)]*\)\s*$', '', x, flags=re.I)
        return x.strip()
    pos_from = lambda t: (re.search(r'Book\s+([\d.]+)\)', t or '', re.I) or [None, None])[1]
    def mk(b, title):
        o = {'a': b['a'], 't': short(b['t'], title), 'p': b['p'] or pos_from(b['t']), 'st': st(b), 'd': b['d']}
        x = bd(b)
        if x != 'K': o['bd'] = x
        if b['ty'] and not re.search('Purchase|KindleUnlimited', b['ty']): o['ty'] = b['ty']
        return o
    grouped, series = set(), []
    for sid, v in series_data.items():
        if not v: continue
        bs = [by.get(n['asin']) or bk(n) for n in v['books']]
        grouped.update(b['a'] for b in bs)
        title = v['meta']['product']['title']['displayString']
        n = max([b['n'] or 0 for b in bs] + [0]) or None
        au = '; '.join(list(dict.fromkeys(b['au'] for b in bs if b['au']))[:2])
        series.append({'id': sid, 't': title, 'au': au, 'n': n, 'books': [mk(b, title) for b in bs]})
    byt, standalone = {}, []
    for b in flatb:
        if b['a'] in grouped: continue
        sname = b['s'] or (re.search(r'\(([^()]*?)\s+Book\s+[\d.]+\)\s*$', b['t'] or '', re.I) or [None, None])[1]
        if sname: byt.setdefault(sname, []).append(b)
        else:
            o = {'a': b['a'], 't': b['t'], 'au': b['au'], 'st': st(b), 'd': b['d']}
            x = bd(b)
            if x != 'K': o['bd'] = x
            standalone.append(o)
    for t, bs in byt.items():
        n = max([b['n'] or 0 for b in bs] + [0]) or None
        au = '; '.join(list(dict.fromkeys(b['au'] for b in bs if b['au']))[:2])
        series.append({'id': None, 't': t, 'au': au, 'n': n, 'books': [mk(b, t) for b in bs]})
    return {'series': series, 'standalone': standalone, 'exported': datetime.date.today().isoformat(), 'total': len(flatb)}

# ---------------------------------------------------------------- what changed since last run
def changes(prev, cur):
    """Human-readable diff between two series.json snapshots (new series, next book now out, new pre-orders)."""
    out = {'new_series': [], 'next_book_out': [], 'next_book_listed': [], 'announced': [], 'new_titles': 0}
    if not prev:
        return out
    pk = {s['t'].lower(): s for s in prev['series']}
    pa = {b['a'] for s in prev['series'] for b in s['books']} | {b['a'] for b in prev['standalone']}
    ca = {b['a'] for s in cur['series'] for b in s['books']} | {b['a'] for b in cur['standalone']}
    out['new_titles'] = len(ca - pa)
    for s in cur['series']:
        p = pk.get(s['t'].lower())
        if not p:
            if all(b['a'] in pa for b in s['books']): continue   # only put together differently
            out['new_series'].append({'title': s['t'], 'have': s['have'], 'of': s['n']}); continue
        if s['st'] == 'next' and (p['st'] != 'next' or (s.get('out') or 0) > (p.get('out') or 0)):
            nxt = (s.get('hi') or 0) + 1
            # Only the page of the series says whether a book is out or announced. The count in the library has both.
            out['next_book_out' if (s.get('nextb') or {}).get('asin') else 'next_book_listed'].append({'title': s['t'], 'next': nxt, 'published': s['n']})
        c, pc = s.get('coming'), p.get('coming')
        if c and (not pc or c.get('num') != pc.get('num') or c.get('date') != pc.get('date')):
            out['announced'].append({'title': s['t'], 'book': c.get('num'), 'date': c.get('date')})
    return out

def held_books(export, dev):
    """What can be read now: a loan given back is not held, and is new when it is borrowed again."""
    books = [b for x in export['series'] for b in x['books']] + export['standalone']
    return {b['a'] for b in books if b['st'] != 'R'} | {i['a'] for i in dev['own'] if i['ot'] == 'Sharing' and i['st'] == 'Active'}

def ask_series(lib, flat, cache):
    """The series whose books may have changed since `cache` ({id: {n: books held, v: answer}})."""
    held = {x['asin']: n.get('acquiredCount') for n in lib if n.get('series') for x in n['series']}
    seen = {b['asin'] for c in cache.values() for b in c['v']['books']}
    # The count leaves some borrowed books out, so a new book is also traced by the series its own entry names.
    grown = {(((((n.get('product') or {}).get('bookSeries') or {}).get('singleBookView') or {}).get('series')) or {}).get('title') for n in flat if n['asin'] not in seen} - {None}
    def same(sid):
        c = cache.get(sid)
        return c and c['n'] == held[sid] and c['v']['meta']['product']['title']['displayString'] not in grown
    return held, [sid for sid in held if not same(sid)]

def draw(data):
    doc = series.run(data); shelf.run(data); progress.drew(data)
    return doc

class Steps:
    """Goes through what has to be asked one by one: tells the pages how far it is, and makes them again now and then."""
    def __init__(self, data, stage, todo): self.data, self.stage, self.todo, self.last = data, stage, todo, time.monotonic()
    def __iter__(self):
        for i, x in enumerate(self.todo):
            if i % 5 == 0 or time.monotonic() - self.last >= EVERY: progress.at(self.data, self.stage, i, len(self.todo))
            yield x
            if time.monotonic() - self.last >= EVERY and i + 1 < len(self.todo): draw(self.data); self.last = time.monotonic()

def ask(data, session, quick, report):
    """Everything the shelves need from Amazon. Returns what is new for the report."""
    csrf = amazon.yourbooks_csrf(session)
    log('signed in to Amazon')
    lib, flat = amazon.library(session, csrf, True), amazon.library(session, csrf, False)
    cache = db.read(data, 'series_books', {}) if quick else {}
    held, todo = ask_series(lib, flat, cache)
    log(f'library: {len(flat)} titles of all readers, returned ones too; asking for the books of {len(todo)} of {len(held)} series')
    books = {sid: cache[sid]['v'] for sid in held if sid not in todo}
    for sid in todo:
        try: books[sid] = amazon.series_books(session, csrf, sid)
        except (RuntimeError, TypeError, KeyError) as e: books[sid] = None; log('series', sid, 'failed:', str(e)[:120])
        time.sleep(0.1)
    db.write(data, 'series_books', {sid: {'n': held[sid], 'v': books[sid]} for sid in held if books[sid]})
    last = db.read(data, 'library'), db.read(data, 'devices')
    export = compact_library(lib, flat, {sid: books[sid] for sid in held})
    db.write(data, 'library', export)
    report.update(titles=export['total'], series=len(export['series']))

    dev = amazon.content(session, db.read(data, 'device_names', {}))
    db.write(data, 'devices', dev)
    report['new'] = len(held_books(export, dev) - (held_books(*last) if all(last) else set()))
    log(f"Content & Devices: lists {len(dev['own'])} books, returned ones too; {len(dev['unknown_devices'])} devices without a name")
    report['unknown_devices'] = dev['unknown_devices']
    if quick: return
    draw(data)   # all books are known now; the rest takes long and fills in
    report['preorders'] = ask_series_pages(data, session, export)

def firsts(data):
    """The books that lead to the series behind an omnibus, or behind one a reader made (enrich.py)."""
    behind = db.table(data, 'series_behind')
    return [first for s in db.read(data, 'series', {}).get('series', []) if s.get('made') and (first := (behind.get(s['k']) or {}).get('first'))]

def name_series(data, session, known, book):
    if book not in known:
        try: known[book] = {'series': amazon.book_series_id(session, book)}
        except amazon.NotSignedIn: raise
        except Exception as e: known[book] = {'series': None, 'error': str(e)[:80]}
        db.put(data, 'book_series', {book: known[book]})
        time.sleep(amazon.PAUSE)
    return known[book].get('series')

def read_page(data, session, sid):
    """Whether it could be read. If not, what it said the last time stays: without it an announced book looks like one that is out."""
    try: page = amazon.series_page(session, sid)
    except amazon.NotSignedIn: raise
    except Exception as e: page = {'error': str(e)[:80]}
    if not page.get('count') and not page.get('error'): page = dict(page, error='no books on it')
    if not page.get('error') or not (db.table(data, 'series_pages').get(sid) or {}).get('count'): db.put(data, 'series_pages', {sid: page})
    if page.get('error'): log(f"  series page {sid} not read: {page['error']}")
    time.sleep(amazon.PAUSE)
    return not page.get('error')

def follow(data, session):
    """The pages of the series just found, so they do not have to wait for next week. session: None to sign in when needed."""
    known, pages = db.table(data, 'book_series'), db.table(data, 'series_pages')
    todo = [b for b in firsts(data) if b not in known or known[b].get('series') and known[b]['series'] not in pages]
    if not todo: return
    session = session or amazon.Session(data)
    ids = {sid for b in todo if (sid := name_series(data, session, known, b))}
    for sid in ids: read_page(data, session, sid)
    log(f'series behind an omnibus: Amazon has a page for {len(ids)} of {len(todo)}')

def ask_series_pages(data, session, export):
    known, ids = db.table(data, 'book_series'), [x['id'] for x in export['series'] if x['id']]
    unnamed = [x for x in export['series'] if not x['id']]
    books = [x['books'][-1]['a'] for x in unnamed] + firsts(data)
    log('series whose page has to be found first:', sum(1 for b in books if b not in known))
    ids += [sid for b in Steps(data, 'series', books) if (sid := name_series(data, session, known, b))]
    ids = list(dict.fromkeys(ids))
    log(f'reading {len(ids)} series pages for new and announced books')
    failed = []
    for i, sid in enumerate(Steps(data, 'series', ids), 1):
        if not read_page(data, session, sid): failed.append(sid)
        if i % 50 == 0: log(f'  {i} of {len(ids)} series pages read')
    if failed:
        log(f'trying {len(failed)} series pages again')
        log(f'series pages not read this time: {sum(not read_page(data, session, sid) for sid in failed)}')
    return sum(1 for v in db.table(data, 'series_pages').values() if v.get('pre'))

def ask_genres(data, session, doc):
    reps = []
    for x in doc['series']:
        ks = [b for b in x['books'] if b.get('bd', 'K') == 'K'] or x['books']
        reps.append([x['k'], ks[-1]['a']])
    db.write(data, 'genre_reps', reps)
    known = db.table(data, 'genres'); todo = list(dict.fromkeys(a for _, a in reps if a not in known))
    log(f'genres: {len(todo)} series without one to look up')
    draw(data)
    for asin in Steps(data, 'genres', todo):
        try: genre = amazon.product_genre(session, asin)
        except amazon.NotSignedIn: raise
        except Exception as e: genre = {'error': str(e)[:80]}
        db.put(data, 'genres', {asin: genre})
        time.sleep(amazon.PAUSE)

def run(data, quick=False, session=None):
    """0 ok, 3 not signed in, 1 other failure. The weekly mail reads last_sync, the pages last_quick."""
    report = {'started': datetime.datetime.now().isoformat(timespec='seconds')}
    try:
        session = session or amazon.Session(data)
        # What the last weekly mail knew. Kept before anything is made from what is asked now, and quick runs must not take news from the next.
        weekly = db.read(data, 'series_weekly')
        before = weekly or ((db.read(data, 'last_sync') or {}).get('ok') and db.read(data, 'series')) or None
        if quick and before and not weekly: db.write(data, 'series_weekly', before)
        ask(data, session, quick, report)
        doc = series.run(data)
        ask_genres(data, session, doc)
        if not quick: db.write(data, 'changes', changes(before, doc)); db.write(data, 'series_weekly', doc)   # at the end: it also says that a first sync got here
        shelf.run(data)
        report.update(finished=datetime.datetime.now().isoformat(timespec='seconds'), ok=True); code = 0
    except amazon.NotSignedIn as e:
        report.update(ok=False, error='not signed in: ' + str(e)[:200]); code = 3
        log('NOT SIGNED IN:', str(e)[:200])
    except Exception as e:   # record why, so the failure mail says it
        traceback.print_exc()
        report.update(ok=False, error=f'{type(e).__name__}: {str(e)[:300]}'); code = 1
    db.write(data, 'last_quick' if quick else 'last_sync', report)
    log('library read:' if report['ok'] else 'library NOT read:', json.dumps(report))
    return code
