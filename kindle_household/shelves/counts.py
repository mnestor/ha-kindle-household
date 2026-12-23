"""How many of what, per reader, for the entities in Home Assistant. What a series counts as is worked out as on the page
(page-view.js); tests/test_counts.py holds the two against each other."""
import datetime
from . import accounts, collections_, db, mail_releases, marks, shelf

AWAY = ('finished', 'paused', 'dropped')
LATELY = datetime.timedelta(days=30)

def _n(x):
    """A number the way the page writes it as a key."""
    x = float(x); return str(int(x)) if x == int(x) else str(x)

def finished_at(s):
    pre, hi = s.get('pre') or {}, s.get('hi') or 0
    out = s.get('n') or 0
    while out > hi and pre.get(_n(out)) is not None: out -= 1
    return max(out, hi), max(s.get('n') or 0, hi, *(float(k) for k in pre), 0)

def new_since(s, fin):
    """'next' for a book that came out since it was finished, 'caught' for one announced since, or None."""
    (out, known), (was_out, was_known) = finished_at(s), fin or [s.get('hi') or 0] * 2
    return 'next' if out > was_out else 'caught' if known > was_known else None

def apart(mark, who, me):
    """What it is to somebody who does not read it, or None. The same as standing() in page-readers.js."""
    if me in who: return None
    return 'ignored' if mark.get('ignored') or mark.get('hidden') else 'undecided' if who else 'unfiled'

def series_kind(s, mark, who, me):
    if away := apart(mark, who, me): return away
    if mark.get('hidden'): return 'hidden'
    status = mark.get('status')
    if status in ('dropped', 'paused'): return status
    if status == 'finished': return new_since(s, mark.get('fin')) or 'finished'
    if s.get('active'): return 'borrow'
    through = mark['on'] if mark.get('on') is not None else s.get('rt')
    ticked = {float(x) for x in mark.get('rd') or []}
    while (through or 0) + 1 in ticked: through = (through or 0) + 1
    pre, n, hi = s.get('pre') or {}, s.get('n') or 0, s.get('hi')
    out = lambda after: any(not pre.get(_n(i)) for i in range(int(after) + 1, int(n) + 1))
    waits = s.get('st') == 'wait'
    if through and (s['pos'].get(_n(through + 1)) is not None or not waits and out(through)): return 'next'
    if s.get('st') == 'next' and hi is not None and out(hi): return 'next'
    return {'caught': 'caught', 'unknown': 'unknown', 'wait': 'unknown'}.get(s.get('st'), 'unnum')

def book_kind(b, mark, who, me):
    if away := apart(mark, who, me): return away
    if mark.get('hidden'): return 'hidden'
    if mark.get('status') in ('dropped', 'finished'): return mark['status']
    return 'borrow' if b.get('st') == 'A' else 'book'

def _reader(data, person, doc, readers, order, today):
    marked = marks.state(data, person)['overrides']
    placed = marks.placements(data)
    rows = [(series_kind(s, marked.get(s['k']) or {}, shelf.readers_of(s['k'], s['books'], readers, order), person), s, s['books'], marked.get(s['k']) or {}) for s in doc['series']]
    rows += [(book_kind(b, marked.get(b['a']) or {}, shelf.readers_of(b['a'], [b, *({'a': a} for a in b.get('also', []))], readers, order), person), None, [b], marked.get(b['a']) or {})
             for b in doc['standalone'] if b['a'] not in placed]
    mine = [r for r in rows if r[0] not in ('unfiled', 'undecided', 'ignored', 'hidden')]
    kinds = [k for k, *_ in mine]
    since = (today - LATELY).isoformat()
    reading = [b['t'] for k, _, books, _ in mine if k not in AWAY for b in books if b.get('at', {}).get('d', '') >= since]
    release = next((r for r in mail_releases.candidates(data, person) if r['date'] >= today), None)
    return {'borrowed': len({b['a'] for _, _, books, _ in mine for b in books if b.get('st') == 'A'}), 'next_out': kinds.count('next'), 'caught_up': kinds.count('caught'),
            'finished': kinds.count('finished'), 'paused': kinds.count('paused'), 'unfiled': sum(1 for k, *_ in rows if k == 'unfiled'),
            'read_lately': None if accounts.shared(data) else len(reading), 'read_lately_titles': reading[:10],
            'next_release': release and release['date'].isoformat(), 'next_release_title': release and release['title']}

def state(data, today=None):
    """Everything the integration shows."""
    today = today or datetime.date.today()
    people, pages, readers = marks.people(data), db.table(data, 'pages'), marks.readers(data)
    order, signed = [p['id'] for p in people], accounts.load(data)
    own = (db.read(data, 'devices') or {}).get('own', [])
    now, last = marks.kindle(data), db.read(data, 'last_sync', {})
    trouble = [f"{p['name']}: {signed[p['id']]['why'] or 'connect it again'}" for p in people if signed.get(p['id'], {}).get('ok') is False]
    return {'readers': [{'id': p['id'], 'name': p['name'], **_reader(data, p['id'], pages[p['id']], readers, order, today)} for p in people if p['id'] in pages],
            'loans': len({i['a'] for i in own if i['ot'] == 'Ku' and i['st'] == 'Active'}), 'titles': (db.read(data, 'library') or {}).get('total'),
            'last_sync': now['books_at'] or None, 'last_weekly': last.get('finished'), 'busy': now['state'] == 'running', 'sign_in_problem': trouble,
            'collections_problem': collections_.trouble(data)}
