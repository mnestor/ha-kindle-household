"""Cover images for books the series pages give no image for: ASIN -> {img, at}, img being Amazon's image id (the part
before the size suffix in m.media-amazon.com/images/I/). ensure() reads the missing ones from the book pages. A miss is
kept for 30 days, so a book without an image is not asked for in every run.
"""
import datetime, re, time
from pathlib import Path
from . import amazon, away, db, marks

MISS_TTL = datetime.timedelta(days=30)
MISSES_FROM = '2026-12-21'   # from 2026-11-18 until this version every book was saved as a miss
GIVE_UP = 5                  # misses in a row, with no hit, that mean the page changed rather than the books
BROKEN = 'covers-broken.txt'

_URL = r'https://(?:m\.media-amazon|images-na\.ssl-images-amazon)\.com/images/(?:[^"&]*?/)?I/([A-Za-z0-9+%-]+)\.'
_MAIN = r'id="(?:landingImage|ebooksImgBlkFront|imgBlkFront)"'
# The ways a book page names its main picture, best first. Not just any picture: that could be another book.
PATTERNS = [re.compile(x) for x in (
    r'"hiRes":"' + _URL,
    r'data-old-hires="' + _URL,
    r'data-a-dynamic-image="\{&quot;' + _URL,
    r'<img[^>]*' + _MAIN + r'[^>]*\ssrc="' + _URL,
    r'<img[^>]*\ssrc="' + _URL + r'[^>]*' + _MAIN,
    r'"large":"' + _URL,
    r'<meta[^>]*property="og:image"[^>]*content="' + _URL,
)]

def load(data):
    """The cache, plus the covers sync.py saw on the series pages."""
    cache = db.table(data, 'covers')
    for page in db.table(data, 'series_pages').values():
        for it in page.get('items') or []:
            if it.get('asin') and it.get('img') and not (cache.get(it['asin']) or {}).get('img'):
                cache[it['asin']] = {'img': it['img'], 'at': datetime.date.today().isoformat()}
    return cache

def img(data, asin, fallback=None, cache=None):
    """Image id for an ASIN: the series-page value if it has one, else the cache."""
    if fallback or not asin: return fallback
    c = cache if cache is not None else load(data)
    return (c.get(asin) or {}).get('img')

def find(page):
    return next((m.group(1) for m in (p.search(page) for p in PATTERNS) if m), None)

def about(asin, page):
    title = (re.search(r'<title[^>]*>([^<]*)', page) or [None, 'no title'])[1].strip()
    return f'{datetime.date.today()} {asin} "{title}", {len(page)} characters'

def describe(asin, page):
    """What to look at when no pattern fits: how pictures are written on this page."""
    seen = [re.sub(r'\s+', ' ', m.group(0)) for m in re.finditer(r'.{0,160}/images/[^"&]*?I/.{0,40}', page)]
    return '\n'.join([about(asin, page) + ': no known cover markup', *seen[:15], ''])

def known(entry, field):
    """Whether a cached answer still counts: found, or missed recently (since misses say if the page is gone)."""
    return bool(entry) and bool(entry.get(field) or (
        'gone' in entry and entry['at'] >= MISSES_FROM and datetime.date.today() - datetime.date.fromisoformat(entry['at']) < MISS_TTL))

def crawl(data, asins, cache, table, *, field, find, describe, broken, name, limit, log):
    """Read the book pages of `asins` and keep what `find` gets from each as cache[asin][field]. Returns the cache."""
    data, today = Path(data), datetime.date.today().isoformat()
    todo = [a for a in dict.fromkeys(asins) if a and not a.startswith('hc-') and not known(cache.get(a), field)]   # a printed book has no page at Amazon
    if not todo: return cache
    try: s = amazon.Session(data)
    except Exception as e:
        log(f'{name}: could not sign in to Amazon:', e); return cache
    misses, hits, note = [], 0, None   # a miss only counts once a hit has shown that the patterns still work
    for n, a in enumerate(todo[:limit], 1):
        try:
            _, page = s.get(f'/dp/{a}')
            found = find(page)
            log(f'{name}:', a, 'found' if found else 'none on its page')
            if found: cache[a] = {field: found, 'at': today}; db.put(data, table, {a: cache[a]}); hits += 1
            else: misses.append(a); note = note or describe(a, page)
        except Exception as e:
            if getattr(e, 'code', None) != 404:
                log(f'{name}:', a, 'failed, stopping until the next run:', e); break   # not signed in, throttled — leave it uncached and stop
            cache[a] = {field: None, 'at': today, 'gone': True}; db.put(data, table, {a: cache[a]})
            log(f'{name}:', a, 'has no page at Amazon any more')
        if not hits and len(misses) == GIVE_UP:
            (data / broken).write_text(note)
            log(f'{name}: {GIVE_UP} books in a row without one, stopping — see {broken}'); break
        time.sleep(1.5)
    if hits:
        missed = {a: {field: None, 'at': today, 'gone': False} for a in misses}
        cache.update(missed); db.put(data, table, missed)
        (data / broken).unlink(missing_ok=True)
    return cache

def dead(data):
    """The books whose Amazon page is gone, as far as a cover or a synopsis was looked for."""
    return {a for t in ('covers', 'synopses') for a, e in db.table(data, t).items() if e.get('gone')}

def ensure(data, asins, limit=30, log=amazon.log):
    """Fetch covers for any of `asins` not in the cache (or whose miss has expired). Returns the cache."""
    return crawl(data, asins, load(data), 'covers', field='img', find=find, describe=describe, broken=BROKEN,
                 name='covers', limit=limit, log=log)

def wanted(data):
    """ASINs worth a cover, most useful first: each series' next unread book (per the reader's marks),
    then its announced next book, then unfiled single books (filed by their cover on the page), then every
    other owned or listed book, newest series first."""
    pages = db.table(data, 'pages')
    first, single, rest = [], [], []
    for reader in marks.ids(data):
        d = pages.get(reader, {})
        ov = marks.state(data, reader)['overrides']
        for s in sorted(d.get('series', []), key=lambda s: s.get('last') or '', reverse=True):
            o = ov.get(s['k']) or {}
            if away.of(o, away.NOTHING_NEXT): continue
            by_pos = {str(b.get('p')): b['a'] for b in s.get('books', []) if b.get('p') is not None}
            for pos, it in (s.get('it') or {}).items(): by_pos.setdefault(str(pos), it[0])
            through = o.get('on') if o.get('on') not in (None, '') else s.get('rt')
            rd = set(int(x) for x in (o.get('rd') or []))
            cur = int(through or 0)
            while (cur + 1) in rd: cur += 1
            nxt = cur + 1 if cur else (int(s['hi']) + 1 if s.get('hi') else 1)
            for pos in (nxt, (s.get('coming') or {}).get('num'), (s.get('nextb') or {}).get('num')):
                if pos is not None and by_pos.get(str(pos)): first.append(by_pos[str(pos)])
            if not by_pos and s.get('books'): first.append(max(s['books'], key=lambda b: b.get('d') or '')['a'])
            rest += list(by_pos.values())
        for b in d.get('standalone', []):
            o = ov.get(b['a']) or {}
            if not away.of(o, away.NOTHING_NEXT): (single if b.get('uf') else rest).append(b['a'])
    seen, out = set(), []
    for a in first + single + rest:
        if a and a not in seen: seen.add(a); out.append(a)
    return out

def fill(data, limit):
    asked = wanted(data); cache = load(data)
    without = [a for a in asked if not (cache.get(a) or {}).get('img')]; due = [a for a in without if not known(cache.get(a), 'img')]
    amazon.log(f'covers: {len(without)} of the {len(asked)} books on the shelves (not only yours: also the rest of each series) have no cover;',
               f'Amazon had none for {len(without) - len(due)} of them, {len(due)} are still to be looked up; looking up {min(limit, len(due))} now')
    ensure(data, asked, limit=limit)
