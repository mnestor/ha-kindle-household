"""Which books form a series, in what order, and what is still missing from it: what Amazon says, and what a reader said."""
import collections, datetime, html, re
from . import amazon, covers, db, marks, progress

WORDS = {'one':1,'two':2,'three':3,'four':4,'five':5,'six':6,'seven':7,'eight':8,'nine':9,'ten':10,'eleven':11,'twelve':12}

def parse_pos(title):
    """Return (pos:float|None, range:(lo,hi)|None, omnibus:bool)"""
    if not title: return None, None, False
    t = title
    m = re.search(r'\bBooks?\s+(\d+)\s*(?:-|–|—|to|through)\s*(\d+)', t, re.I)
    if m: return None, (int(m.group(1)), int(m.group(2))), True
    m = re.search(r'\bVolumes?\s+(\d+)\s*(?:-|–|—|to)\s*(\d+)', t, re.I)
    if m: return None, (int(m.group(1)), int(m.group(2))), True
    if re.search(r'complete (series|collection|saga|trilogy)|box ?set|omnibus|collection\b', t, re.I):
        return None, None, True
    m = re.search(r'\bBook\s+(\d+(?:\.\d+)?)\b', t, re.I)
    if m: return float(m.group(1)), None, False
    m = re.search(r'\bBook\s+(one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)\b', t, re.I)
    if m: return float(WORDS[m.group(1).lower()]), None, False
    m = re.search(r'\bVol(?:ume|\.)?\s*(\d+(?:\.\d+)?)\b', t, re.I)
    if m: return float(m.group(1)), None, False
    m = re.search(r'\bPart\s+(\d+)\b', t, re.I)
    if m: return float(m.group(1)), None, False
    m = re.search(r'\b#\s?(\d+)\b', t)
    if m: return float(m.group(1)), None, False
    return None, None, False

def num(p):
    try: return float(p)
    except: return None

def fmt(x):
    return int(x) if x is not None and float(x).is_integer() else x

def slug(s):
    return re.sub(r'[^a-z0-9]+','-', s.lower()).strip('-')[:60]

def day(text):
    try: return datetime.datetime.strptime(text, '%B %d, %Y').strftime('%Y-%m-%d')
    except ValueError: return ''

def run(data):
    """Works it out from the last look at Amazon, and keeps it."""
    d = db.read(data, 'library')
    known_covers = covers.load(data)   # asin -> {img}
    series_pages, book_series = db.table(data, 'series_pages'), db.table(data, 'book_series')
    S, ST = d['series'], d['standalone']
    owned = db.read(data, 'devices', {'own': []})['own']   # Manage Your Content
    placed = marks.placements(data)
    going = progress.going(data)

    # Amazon also calls family sharing, Audible extras and lapsed offers an active borrow, for years. A loan given back
    # from the page (returns.py) is known here before the next sync.
    if owned:
        loans = {i['a'] for i in owned if i['ot'] == 'Ku'}
        gone = {i['a'] for i in owned if i.get('st') == 'Revoked'} - {i['a'] for i in owned if i.get('st') == 'Active'}
        for b in [b for s in S for b in s['books']] + ST:
            if b['st'] == 'A' and b['a'] not in loans: b['st'] = 'O'
            elif b['st'] == 'A' and b['a'] in gone: b['st'] = 'R'

    # merge series that share a title (Amazon splits novellas/box sets into a title-only group)
    merged = collections.OrderedDict()
    for s in S:
        k = s['t'].strip().lower()
        if k in merged:
            m = merged[k]
            m['books'].extend(s['books'])
            m['n'] = max(m['n'] or 0, s['n'] or 0) or None
            m['id'] = m['id'] or s['id']
            if not m['au']: m['au'] = s['au']
        else:
            merged[k] = dict(s, books=list(s['books']))

    # Single books a reader put into a series. First in the list: the last book stands for the series elsewhere.
    loose = {i['a']: {'a': i['a'], 't': html.unescape(i['t']), 'au': None, 'st': 'O', 'd': day(i['d'] or '')} for i in owned if i['ot'] == 'Sharing'}
    loose.update({b['a']: b for b in sorted(ST, key=lambda b: b['d'])})
    grouped = {b['a'] for s in merged.values() for b in s['books']}
    for a, place in placed.items():
        if a not in loose or a in grouped: continue   # Amazon has since put it into a series itself, or it is gone
        title = place['s'].strip()
        s = merged.setdefault(title.lower(), {'id': None, 't': title, 'au': None, 'n': None, 'books': []})
        s['au'] = s['au'] or loose[a]['au']
        s['books'].insert(0, dict(loose[a], p=place['n'], pl=1))
    ST = [b for b in ST if b['a'] not in placed or b['a'] in grouped]
    S = list(merged.values())

    out = []
    seen_keys = set()
    for s in S:
        key = s['id'] or 'ttl-' + slug(s['t'])
        if key in seen_keys:
            key += '-2'
        seen_keys.add(key)
        books = []
        for b in s['books']:
            p = num(b.get('p'))
            rng = None; omni = False
            if p is None:
                p, rng, omni = parse_pos(b['t'])
            books.append({'a': b['a'], 't': b['t'], 'p': fmt(p), 'r': list(rng) if rng else None, 'o': omni,
                          'st': b['st'], 'bd': b.get('bd','K'), 'd': b['d'], **({'pl': 1} if b.get('pl') else {})})
        # same title listed twice at different positions = a re-released edition that got renumbered;
        # collapse to the lower position and don't let the stale higher number inflate the series length
        by_title = {}
        for b in books:
            if b['p'] is None: continue
            kt = re.sub(r'\W+', ' ', b['t'].lower()).strip()
            by_title.setdefault(kt, []).append(b)
        dropped_pos = set()
        for bs in by_title.values():
            ps = sorted({b['p'] for b in bs})
            if len(ps) > 1:
                for b in bs:
                    if b['p'] != ps[0]:
                        dropped_pos.add(b['p']); b['p'] = ps[0]
        # positions covered
        covered = {}
        PRI = {'A':3,'R':2,'P':2,'O':1}
        for b in books:
            ps = []
            if b['p'] is not None: ps = [b['p']]
            elif b['r']: ps = list(range(b['r'][0], b['r'][1]+1))
            for p in ps:
                cur = covered.get(p)
                if cur is None or PRI[b['st']] > PRI[cur]:
                    covered[p] = b['st']
        n = s['n']
        hi = max(covered) if covered else None
        if n and hi and hi > n:  # numberOfBooks stale/wrong; trust owned
            n = int(hi) if float(hi).is_integer() else n
        if n and n in dropped_pos and n not in covered and float(n) not in covered:
            n -= 1  # the stale duplicate was the only thing claiming that position
        # pre-order info from the Amazon series page (fresher than per-book metadata)
        sid = s['id'] or book_series.get(s['books'][-1]['a'], {}).get('series')
        pre = {}
        items = {}
        page = series_pages.get(sid) if sid else None
        if page and not page.get('error') and page.get('count'):
            if page['count'] >= (hi or 0):
                n = page['count']
            for p in page.get('pre', []):
                try: pre[int(p['num'])] = p.get('date') or ''
                except: pass
            for it in page.get('items', []):
                try: items[int(it['num'])] = {'asin': it.get('asin'), 'title': it.get('title'), 'img': it.get('img') or (known_covers.get(it.get('asin')) or {}).get('img')}
                except: pass
        # Not looked up yet in the sync that is going on: then nothing can be said about what comes next.
        waits = going and (sid not in series_pages if sid else s['books'][-1]['a'] not in book_series)
        # positions above what they have that are actually purchasable today
        out_ahead = [i for i in range(int(hi) + 1, (n or 0) + 1) if i not in pre] if (hi and n and not waits) else []
        total_known = n
        coming = min((i for i in pre if hi is None or i > hi), default=None)
        next_out = out_ahead[0] if out_ahead else None
        dates = sorted(b['d'] for b in books)
        unnumbered = sum(1 for b in books if b['p'] is None and not b['r'])
        active = any(b['st']=='A' for b in books)
        all_audio = all(b['bd']=='A' for b in books)
        # gaps: integer positions 1..hi missing
        gaps = []
        if hi:
            for i in range(1, int(hi)+1):
                if i not in covered and float(i) not in covered:
                    gaps.append(i)
        if waits: stt = 'wait'
        elif total_known and hi is not None and (hi >= total_known or not out_ahead):
            stt = 'caught'   # have everything actually released
        elif hi is not None and total_known and out_ahead:
            stt = 'next'     # a released book is waiting
        elif hi is not None:
            stt = 'unknown'  # series length unknown
        else:
            stt = 'unnum'
        out.append({
            'k': key, 't': s['t'], 'au': s['au'] or '', 'n': total_known, 'hi': fmt(hi),
            'have': len(covered), 'unnum': unnumbered, 'gaps': gaps, 'active': active, 'audio': all_audio,
            'first': dates[0], 'last': dates[-1], 'st': stt, 'pre': {str(k): v for k, v in pre.items()}, 'coming': (dict({'num': coming, 'date': pre[coming]}, **items.get(coming, {})) if coming else None), 'out': len(out_ahead),
            'nextb': (dict({'num': next_out}, **items.get(next_out, {})) if next_out else None),
            # every position they do NOT own, so the page can still link the book on Amazon
            'it': {str(i): [v.get('asin'), v.get('title')] for i, v in sorted(items.items())
                   if v.get('asin') and i not in covered and float(i) not in covered},
            'pos': {str(fmt(k)): v for k, v in covered.items()},
            'books': sorted(books, key=lambda b: ((b['p'] if b['p'] is not None else (b['r'][0] if b['r'] else 999)), b['d']))
        })

    standalone = [{'a': b['a'], 't': b['t'], 'au': b.get('au') or '', 'st': b['st'], 'bd': b.get('bd','K'), 'd': b['d']} for b in ST]
    standalone.sort(key=lambda b: b['d'], reverse=True)

    result = {'exported': d['exported'], 'total': d['total'], 'series': out, 'standalone': standalone}
    db.write(data, 'series', result)
    states = collections.Counter(s['st'] for s in out)
    words = {'next': 'with a next book out', 'caught': 'caught up', 'wait': 'waiting for an announced book', 'unnum': 'without book numbers', 'unknown': 'of unknown length'}
    amazon.log(f'shelves made: {len(out)} series of all readers ({", ".join(f"{n} {words.get(k, k)}" for k, n in states.most_common())}); {sum(1 for s in out if s["active"])} with a borrowed book')
    return result
