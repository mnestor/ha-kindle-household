"""Which books form a series, in what order, and what is still missing from it: what Amazon says, and what a reader said."""
import collections, datetime, html, re
from . import amazon, covers, db, marks, physical, progress, sets, synopsis

def parse_pos(title):
    """Return (pos:float|None, range:(lo,hi)|None, omnibus:bool)"""
    if not title: return None, None, False
    t = title
    if held := sets.span(t): return None, held, True
    if sets.is_set(t) or re.search(r'collection\b', t, re.I):
        return None, None, True
    m = re.search(r'\bBook\s+(\d+(?:\.\d+)?)\b', t, re.I)
    if m: return float(m.group(1)), None, False
    m = re.search(r'\bBook\s+(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b', t, re.I)
    if m: return float(sets.WORDS[m.group(1).lower()]), None, False
    m = re.search(r'\bVol(?:ume|\.)?\s*(\d+(?:\.\d+)?)\b', t, re.I)
    if m: return float(m.group(1)), None, False
    m = re.search(r'\bPart\s+(\d+)\b', t, re.I)
    if m: return float(m.group(1)), None, False
    m = re.search(r'\b#\s?(\d+)\b', t)
    if m: return float(m.group(1)), None, False
    return None, None, False

def num(p):
    try: return float(p)
    except (TypeError, ValueError): return None

def fmt(x):
    return int(x) if x is not None and float(x).is_integer() else x

def slug(s):
    return re.sub(r'[^a-z0-9]+','-', s.lower()).strip('-')[:60]

def day(text):
    try: return datetime.datetime.strptime(text, '%B %d, %Y').strftime('%Y-%m-%d')
    except ValueError: return ''

def _loans(owned, books):
    """Amazon also calls family sharing, Audible extras and lapsed offers an active borrow, for years. A loan given back
    from the page (returns.py) is known here before the next sync."""
    if not owned: return
    loans = {i['a'] for i in owned if i['ot'] == 'Ku'}
    gone = {i['a'] for i in owned if i.get('st') == 'Revoked'} - {i['a'] for i in owned if i.get('st') == 'Active'}
    for b in books:
        if b['st'] == 'A' and b['a'] not in loans: b['st'] = 'O'
        elif b['st'] == 'A' and b['a'] in gone: b['st'] = 'R'

def _by_title(found):
    """{title: series}. Amazon splits novellas and box sets into a group of the same name."""
    merged = {}
    for s in found:
        k = s['t'].strip().lower()
        if k not in merged: merged[k] = dict(s, books=list(s['books'])); continue
        m = merged[k]
        m['books'].extend(s['books'])
        m['n'] = max(m['n'] or 0, s['n'] or 0) or None
        m['id'], m['au'] = m['id'] or s['id'], m['au'] or s['au']
    return merged

def _unpack(merged):
    """A series of sets ("Road Collections") beside the series of its stories: a set that names its books goes there, as the
    books in it. Only when one series of that author fits; what is left without a set is gone."""
    for key, s in list(merged.items()):
        if not sets.OF_SETS.search(s['t']): continue
        for b in [b for b in s['books'] if sets.span(b['t'])]:
            fit = [t for t in merged.values() if not sets.OF_SETS.search(t['t']) and sets.holds(s['t'], b['t'], t['t'])
                   and not (s['au'] and t['au'] and sets.writer(s['au']) != sets.writer(t['au']))]
            if len(fit) != 1 or any(x['a'] == b['a'] for x in fit[0]['books']): continue
            fit[0]['books'].insert(0, {k: v for k, v in b.items() if k != 'p'})   # its number was the place among the sets
            s['books'].remove(b)
        if not s['books']: del merged[key]

def _put_in(merged, single, owned, placed):
    """Adds the single books a reader put into a series, and returns the ones that stay single."""
    loose = {i['a']: {'a': i['a'], 't': html.unescape(i['t']), 'au': None, 'st': 'O', 'd': day(i['d'] or '')} for i in owned if i['ot'] == 'Sharing'}
    loose.update({b['a']: b for b in sorted(single, key=lambda b: b['d'])})
    grouped = {b['a'] for s in merged.values() for b in s['books']}
    for a, place in placed.items():
        if a not in loose or a in grouped: continue   # Amazon has since put it into a series itself, or it is gone
        title = place['s'].strip()
        s = merged.setdefault(title.lower(), {'id': None, 't': title, 'au': None, 'n': None, 'books': []})
        s['au'] = s['au'] or loose[a]['au']
        s['books'].insert(0, dict(loose[a], p=place['n'], pl=1))   # first: the last book stands for the series elsewhere
        grouped.add(a)
    since = {}
    for b in single: since[b['a']] = min(b['d'], since.get(b['a'], b['d']))
    for a, b in sorted(loose.items(), key=lambda x: (since.get(x[0], x[1]['d']), x[0])):
        name = None if a in grouped else sets.stands_for(b['t'])
        if not name: continue
        s = next((s for s in merged.values() if sets.bare(s['t']) == sets.bare(name)), None)
        if s and s['au'] and b.get('au') and sets.writer(s['au']) != sets.writer(b['au']): continue   # another one of that name
        # Known by its book, so everything said about the single book goes for the series.
        s = s or merged.setdefault(name.lower(), {'id': None, 'k': a, 't': name, 'au': b.get('au'), 'n': None, 'books': []})
        s['books'].insert(0, dict(b, lo=1)); grouped.add(a)
    return [b for b in single if b['a'] not in grouped]

def _printed(merged, single, printed):
    """The household's printed books (physical.py): into the series of that name, or one of their own. Returns the single ones."""
    alone = []
    for id, p in sorted(printed.items(), key=lambda x: x[1]['d']):
        b = {'a': physical.asin(id), 't': p['t'], 'au': p.get('au') or None, 'st': 'P', 'bd': 'H', 'd': p['d'], 'ph': 1}
        if not p.get('s'): alone.append(b); continue
        s = next((s for s in merged.values() if sets.bare(s['t']) == sets.bare(p['s']) and not (s['au'] and p.get('au') and sets.writer(s['au']) != sets.writer(p['au']))), None)
        s = s or merged.setdefault(f"hcs-{p['sid']}", {'id': None, 'k': f"hcs-{p['sid']}", 't': p['s'], 'au': p.get('au'), 'n': None, 'books': []})
        s['books'].insert(0, dict(b, p=p.get('p')))   # first: the last book stands for the series at Amazon
    return single + alone

def _numbered(found, title, words, held):
    """The books with their place in the series, and the places nothing holds any more. held: how many a complete one
    has, unless it says so itself."""
    books, of_sets = [], sets.OF_SETS.search(title)
    for b in found:
        said, rng, omni = b.get('p'), None, False
        p = num(said) if not isinstance(said, list) else None
        if isinstance(said, list): rng, omni = said, True
        elif p is None:
            p, rng, omni = parse_pos(b['t'])
            if omni and not rng and not of_sets:
                last = sets.count(b['t'], (words.get(b['a']) or {}).get('text')) or (held if sets.whole(b['t']) else None)
                if last: rng = 1, last
        elif not of_sets and not b.get('pl') and (rng := sets.span(b['t'])): p, omni = None, True   # Amazon's number is the place of the set, among the stories
        books.append({'a': b['a'], 't': b['t'], 'p': fmt(p), 'r': list(rng) if rng else None, 'o': omni,
                      'st': b['st'], 'bd': b.get('bd', 'K'), 'd': b['d'], **{k: 1 for k in ('pl', 'lo', 'ph') if b.get(k)}})
    # The same title at two places is a new edition that got another number. The lower one counts, or the series looks longer than it is.
    by_title, dropped = {}, set()
    for b in books:
        if b['p'] is not None: by_title.setdefault(re.sub(r'\W+', ' ', b['t'].lower()).strip(), []).append(b)
    for same in by_title.values():
        lowest = min(b['p'] for b in same)
        for b in same:
            if b['p'] != lowest: dropped.add(b['p']); b['p'] = lowest
    return books, dropped

def _covered(books):
    """{place: how they have it}, the best way where there are several."""
    best, covered = {'A': 3, 'R': 2, 'P': 2, 'O': 1}, {}
    for b in books:
        held = [b['p']] if b['p'] is not None else range(b['r'][0], b['r'][1] + 1) if b['r'] else []
        for p in held:
            if p not in covered or best[b['st']] > best[covered[p]]: covered[p] = b['st']
    return covered

def _announced(page, known_covers):
    """What the page of the series says: {place: date} of the pre-orders and {place: book}. One without a whole number has no place."""
    pre, items = {}, {}
    for p in page.get('pre', []):
        if (at := _whole(p)) is not None: pre[at] = p.get('date') or ''
    for i in page.get('items', []):
        if (at := _whole(i)) is not None: items[at] = {'asin': i.get('asin'), 'title': i.get('title'), 'img': i.get('img') or (known_covers.get(i.get('asin')) or {}).get('img')}
    return pre, items

def _whole(item):
    try: return int(item['num'])
    except (KeyError, TypeError, ValueError): return None

def _one(s, key, series_pages, book_series, known_covers, going, words, behind):
    """One series as the page shows it."""
    made = not s['id'] and all(b.get('pl') or b.get('lo') or b.get('ph') for b in s['books'])   # Amazon knows no such series
    real = behind.get(key) or {} if made else {}   # what enrich.py found out about it
    asks = real.get('first') if made else s['books'][-1]['a']   # the book whose page names the series
    sid = s['id'] or book_series.get(asks, {}).get('series')
    page = series_pages.get(sid) if sid else None
    if not page or page.get('error') or not page.get('count'): page = None
    books, dropped = _numbered(s['books'], s['t'], words, real.get('held') or s['n'])
    covered = _covered(books)
    n, hi = s['n'] or real.get('n'), max(covered, default=None)
    if not n and any(b['r'] and sets.whole(b['t']) for b in books): n = int(hi)
    if n and hi and hi > n and float(hi).is_integer(): n = int(hi)   # Amazon's count is behind; what they have is right
    if n and n in dropped and n not in covered: n -= 1   # only the old number of a new edition made it that long
    pre, items = {}, {}
    if page:   # fresher than what the books say
        if page['count'] >= (hi or 0): n = page['count']
        pre, items = _announced(page, known_covers)
    elif real.get('pre'):   # what Hardcover says is coming, for a series Amazon has no page of
        pre = {int(at): datetime.date.fromisoformat(d).strftime('%B %-d, %Y') for at, d in real['pre'].items()}
    if any(b['o'] for b in books) and not sets.OF_SETS.search(s['t']):   # sets have places at the end, but are no next book
        mine = {b['a'] for b in books}
        places = {num(b['p']) for b, now in zip(s['books'], books, strict=True) if now['r'] and isinstance(b.get('p'), (str, int, float))}
        while n and n > (hi or 0) and (n in places or items.get(n, {}).get('asin') in mine or sets.is_set(items.get(n, {}).get('title'))): n -= 1
    # Not looked up yet in the sync that is going on: then nothing can be said about what comes next.
    waits = going and (sid not in series_pages if sid else asks and asks not in book_series)
    out = [i for i in range(int(hi) + 1, (n or 0) + 1) if i not in pre] if hi and n and not waits else []   # can be bought today
    coming, next_out = min((i for i in pre if hi is None or i > hi), default=None), out[0] if out else None
    if waits: state = 'wait'
    elif hi is None: state = 'unnum'
    elif n and out: state = 'next'
    else: state = 'caught' if n else 'unknown'
    dates = sorted(b['d'] for b in books)
    return {
        'k': key, 't': s['t'], 'au': s['au'] or '', 'n': n, 'hi': fmt(hi),
        'have': len(covered), 'unnum': sum(1 for b in books if b['p'] is None and not b['r']), 'gaps': [i for i in range(1, int(hi or 0) + 1) if i not in covered],
        'active': any(b['st'] == 'A' for b in books), 'audio': all(b['bd'] == 'A' for b in books),
        'first': dates[0], 'last': dates[-1], 'st': state, 'pre': {str(k): v for k, v in pre.items()}, 'coming': {'num': coming, 'date': pre[coming], **items.get(coming, {})} if coming else None, 'out': len(out),
        'nextb': {'num': next_out, **items.get(next_out, {})} if next_out else None,
        # every place they do NOT have, so the page can still link the book on Amazon
        'it': {str(i): [v.get('asin'), v.get('title')] for i, v in sorted(items.items()) if v.get('asin') and i not in covered},
        'pos': {str(fmt(k)): v for k, v in covered.items()},
        **({'made': 1} if made else {}), **({'sid': sid} if made and page else {}),
        'books': sorted(books, key=lambda b: (b['p'] if b['p'] is not None else b['r'][0] if b['r'] else 999, b['d'])),
    }

def run(data):
    """Works it out from the last look at Amazon, and keeps it."""
    d = db.read(data, 'library')
    owned = db.read(data, 'devices', {'own': []})['own']   # Manage Your Content
    _loans(owned, [b for s in d['series'] for b in s['books']] + d['standalone'])
    merged = _by_title(d['series'])
    _unpack(merged)
    single = _printed(merged, _put_in(merged, d['standalone'], owned, marks.placements(data)), physical.books(data))
    known = db.table(data, 'series_pages'), db.table(data, 'book_series'), covers.load(data), progress.going(data), synopsis.load(data), db.table(data, 'series_behind')
    out, keys = [], set()
    for s in merged.values():
        key = s['id'] or s.get('k') or 'ttl-' + slug(s['t'])
        if key in keys: key += '-2'
        keys.add(key)
        out.append(_one(s, key, *known))
    standalone = [{'a': b['a'], 't': b['t'], 'au': b.get('au') or '', 'st': b['st'], 'bd': b.get('bd', 'K'), 'd': b['d'], **({'ph': 1} if b.get('ph') else {})} for b in single]
    standalone.sort(key=lambda b: b['d'], reverse=True)
    result = {'exported': d['exported'], 'total': d['total'], 'series': out, 'standalone': standalone}
    db.write(data, 'series', result)
    states = collections.Counter(s['st'] for s in out)
    words = {'next': 'with a next book out', 'caught': 'caught up', 'wait': 'waiting for an announced book', 'unnum': 'without book numbers', 'unknown': 'of unknown length'}
    amazon.log(f'shelves made: {len(out)} series of all readers ({", ".join(f"{n} {words.get(k, k)}" for k, n in states.most_common())}); {sum(1 for s in out if s["active"])} with a borrowed book')
    return result
