"""The library for an assistant such as Claude: the Model Context Protocol (https://modelcontextprotocol.io), over HTTP.

One POST is one JSON-RPC message, answered in one JSON document; nothing is kept between them. Who asks is said by
whoever is in front: the integration in Home Assistant, which checked the sign-in (web.Integration), or this app's own
sign-in for the standalone container (oauth.py). Everybody sees the whole household's library, and their own marks.

What it can change: the household's printed books (physical.py), and nothing else.
"""
import datetime, json, re, time
from . import db, marks, physical

VERSIONS = ('2025-06-18', '2025-03-26', '2024-11-05')   # newest first; the client's, if it is one of these
WAIT = 25   # seconds a search of Hardcover may take; the app's lookup job answers it
MOST = 40   # rows one answer holds

INSTRUCTIONS = ('The household\'s books: the Kindle library, with what each reader marked, and the books they have in print. '
                'A series row says how many books are out, which the household has and how, and what is announced. '
                'Printed books can be added: find one on Hardcover with find_printed_book first, then add it by its id.')

class Failed(Exception):
    """A tool that cannot do what was asked; the text says why, to the assistant."""

# --- what the household has, as plain data ---
HOW = {'A': 'Kindle Unlimited, borrowed now', 'R': 'Kindle Unlimited, returned', 'P': 'bought', 'O': 'shared in the family'}

def _how(b):
    if b.get('ph'): return 'print'
    return HOW.get(b['st'], 'in the library') + {'A': ', audiobook', 'H': ', print'}.get(b.get('bd'), '')

def _marks(o, person):
    """What a reader said of a row."""
    status = 'hidden' if o.get('hidden') else 'ignored' if o.get('ignored') else o.get('status') or 'reading'
    out = {'status': status, **({'rating': o['stars']} if o.get('stars') else {}), **({'note': o['note']} if o.get('note') else {})}
    if (o.get('stop') or {}).get('b'): out['stopped_at'] = f"book {o['stop']['b']}" + (f", chapter {o['stop']['c']}" if o['stop'].get('c') else '')
    return out

def rows(data, person):
    """Every series and single book of the household, as one reader sees them."""
    pages, elsewhere = db.table(data, 'pages').get(person) or {}, db.table(data, 'elsewhere').get(person) or {}
    names = {p['id']: p['name'] for p in marks.people(data)}
    over, who = marks.state(data, person)['overrides'], marks.readers(data)
    seen, out = set(), []
    lent = pages.get('lent') or {}
    for doc in (pages, lent, elsewhere):
        for s in doc.get('series') or []:
            if s['k'] in seen: continue
            seen.add(s['k'])
            out.append(_series(s, over.get(s['k']) or {}, person, [names.get(p, p) for p in who.get(s['k']) or s.get('by') or []]))
        for b in doc.get('standalone') or []:
            if b['a'] in seen: continue
            seen.add(b['a'])
            out.append(_single(b, over.get(b['a']) or {}, person, [names.get(p, p) for p in who.get(b['a']) or b.get('by') or []]))
    return out

def _day(text):
    """An announced date, such as "February 1, 2027", as something that sorts. Those without one last."""
    try: return datetime.datetime.strptime(text or '', '%B %d, %Y').date().isoformat()
    except ValueError: return '9999'

def _series(s, o, person, readers):
    coming = s.get('coming') or {}
    out = {'id': s['k'], 'kind': 'series', 'title': s['t'], 'author': s.get('au') or None, 'genre': o.get('genre') or s.get('g'),
           'readers': readers, 'books_out': s.get('n'), 'highest_held': s.get('hi'),
           'held': [{'number': b.get('p'), 'title': b['t'], 'how': _how(b), 'added': b.get('d') or None} for b in s['books']],
           'missing': s.get('gaps') or [], **_marks(o, person)}
    if s.get('st') == 'next' and s.get('nextb'): out['next_out'] = s['nextb']['num']
    if coming.get('num'): out['announced'] = {'number': coming['num'], 'date': coming.get('date') or None}
    return out

def _single(b, o, person, readers):
    return {'id': b['a'], 'kind': 'book', 'title': b['t'], 'author': b.get('au') or None, 'genre': o.get('genre') or b.get('g'),
            'readers': readers, 'how': _how(b), 'added': b.get('d') or None, **_marks(o, person)}

def _words(r): return ' '.join([r['title'], r.get('author') or '', *(h['title'] for h in r.get('held') or [])]).lower()

def _short(r):
    """A row in a list: enough to choose it, not all of it."""
    keep = ('id', 'kind', 'title', 'author', 'status', 'rating', 'readers', 'how', 'books_out', 'highest_held', 'next_out', 'announced')
    out = {k: r[k] for k in keep if r.get(k) not in (None, [], '')}
    if r['kind'] == 'series': out['ways'] = sorted({h['how'].split(',')[0] for h in r['held']})
    return out

# --- the tools ---
def _find(data, person, a):
    words = (a.get('query') or '').lower().split()
    if not words: raise Failed('query: some words of a title or an author')
    hits = [r for r in rows(data, person) if all(w in _words(r) for w in words)]
    return {'found': len(hits), 'rows': [_short(r) for r in hits[:MOST]]}

SHOWS = {
    'next_out': lambda r: 'next_out' in r and r['status'] == 'reading',
    'announced': lambda r: 'announced' in r and r['status'] not in ('hidden', 'ignored', 'dropped'),
    'reading': lambda r: r['status'] == 'reading' and r['readers'],
    'finished': lambda r: r['status'] == 'finished', 'paused': lambda r: r['status'] == 'paused', 'dropped': lambda r: r['status'] == 'dropped',
    'unfiled': lambda r: not r['readers'],
    'print': lambda r: r.get('how') == 'print' or any(h['how'] == 'print' for h in r.get('held') or []),
    'kindle_unlimited': lambda r: 'Kindle Unlimited' in (r.get('how') or '') or any('Kindle Unlimited' in h['how'] for h in r.get('held') or []),
    'audiobook': lambda r: 'audiobook' in (r.get('how') or '') or any('audiobook' in h['how'] for h in r.get('held') or []),
    'rated': lambda r: 'rating' in r,
}

def _list(data, person, a):
    show, mine = a.get('show') or 'reading', a.get('mine', True)
    if show not in SHOWS: raise Failed(f"show: one of {', '.join(SHOWS)}")
    name = next((p['name'] for p in marks.people(data) if p['id'] == person), None)
    hits = [r for r in rows(data, person) if SHOWS[show](r) and (not mine or show == 'unfiled' or name in r['readers'])]
    if show == 'announced': hits.sort(key=lambda r: _day(r['announced']['date']))
    if show == 'rated': hits.sort(key=lambda r: -r['rating'])
    return {'found': len(hits), 'rows': [_short(r) for r in hits[:MOST]], **({'more': len(hits) - MOST} if len(hits) > MOST else {})}

def _details(data, person, a):
    r = next((r for r in rows(data, person) if r['id'] == a.get('id')), None)
    if not r: raise Failed('id: a series or book id from search_library or list_shelf')
    return r

def _printed(data, person, a):
    return {'books': [{'hardcover_id': b['id'], 'title': b['t'], 'author': b.get('au'), 'series': b.get('s'), 'number': b.get('p'), 'added': b.get('d')}
                      for b in physical.shown(data)['books']]}

def _find_printed(data, person, a):
    physical.ask_search(data, a.get('query'))
    asked = physical.shown(data)['asked']
    for _ in range(WAIT * 2):
        found = physical.shown(data)['found']
        if found.get('at') == asked:
            if found.get('error'): raise Failed(found['error'])
            have = {b['id'] for b in physical.shown(data)['books']}
            return {'books': [{'hardcover_id': b['id'], 'title': b['t'], 'author': b.get('au'), 'series': b.get('s'), 'number': b.get('p'), 'year': b.get('year'),
                               'already_added': b['id'] in have} for b in found.get('books') or []]}
        time.sleep(.5)
    raise Failed('Hardcover did not answer in time. Try again in a minute.')

def _add(data, person, a):
    try: physical.add(data, a.get('hardcover_id'), person)
    except ValueError: raise Failed('hardcover_id: one that the last find_printed_book found') from None
    return {'added': a['hardcover_id'], 'note': 'It is on the shelves within a minute.', **_printed(data, person, a)}

def _remove(data, person, a):
    try: physical.remove(data, a.get('hardcover_id'))
    except ValueError: raise Failed('hardcover_id: one of list_printed_books') from None
    return {'removed': a['hardcover_id'], **_printed(data, person, a)}

def _obj(props, required=()):
    return {'type': 'object', 'properties': props, 'required': list(required), 'additionalProperties': False}

TOOLS = [
    ('search_library', 'Find series and books of the household by words of the title, of a book in a series, or of the author.', _obj({'query': {'type': 'string'}}, ['query']), _find, True),
    ('list_shelf', 'List one part of the shelf. next_out: a next book can be bought now. announced: a next book has a date, soonest first. '
                   'reading, finished, paused, dropped: by the reader\'s own status. unfiled: nobody said it is theirs. print, kindle_unlimited, audiobook: by how it was got. rated: by the reader\'s rating. '
                   'mine: only what the asking reader reads (default true).',
     _obj({'show': {'type': 'string', 'enum': list(SHOWS)}, 'mine': {'type': 'boolean'}}), _list, True),
    ('get_details', 'Everything about one series or book: each book held and how, what is missing, announced, the reader\'s status, rating, note and where they stopped.', _obj({'id': {'type': 'string'}}, ['id']), _details, True),
    ('list_printed_books', 'The books the household has in print.', _obj({}), _printed, True),
    ('find_printed_book', 'Search Hardcover for a book to add as printed. Takes a few seconds. Gives hardcover_id for add_printed_book.', _obj({'query': {'type': 'string', 'description': 'title and author'}}, ['query']), _find_printed, True),
    ('add_printed_book', 'Add a book the last find_printed_book found to the household\'s printed books. Its series then shows what comes next.', _obj({'hardcover_id': {'type': 'integer'}}, ['hardcover_id']), _add, False),
    ('remove_printed_book', 'Take a book off the household\'s printed books.', _obj({'hardcover_id': {'type': 'integer'}}, ['hardcover_id']), _remove, False),
]
BY_NAME = {t[0]: t for t in TOOLS}

def _listed():
    return [{'name': n, 'description': d, 'inputSchema': s, 'annotations': {'readOnlyHint': ro, 'destructiveHint': n == 'remove_printed_book', 'openWorldHint': n == 'find_printed_book'}} for n, d, s, _, ro in TOOLS]

# --- the protocol ---
def _error(id, code, text): return {'jsonrpc': '2.0', 'id': id, 'error': {'code': code, 'message': text}}

def answer(data, person, message):
    """One JSON-RPC message -> the answer, or None for a notification. person: the reader who asks."""
    if not isinstance(message, dict) or message.get('jsonrpc') != '2.0' or not isinstance(message.get('method'), str):
        return _error(message.get('id') if isinstance(message, dict) else None, -32600, 'not a JSON-RPC 2.0 request')
    id, method, params = message.get('id'), message['method'], message.get('params') or {}
    if 'id' not in message: return None   # notifications/initialized and the like: nothing to say
    if not isinstance(params, dict): return _error(id, -32602, 'params: an object')
    if method == 'initialize':
        asked = params.get('protocolVersion')
        return {'jsonrpc': '2.0', 'id': id, 'result': {'protocolVersion': asked if asked in VERSIONS else VERSIONS[0], 'capabilities': {'tools': {}},
                                                        'serverInfo': {'name': 'kindle-household', 'title': 'Kindle household', 'version': '1'}, 'instructions': INSTRUCTIONS}}
    if method == 'ping': return {'jsonrpc': '2.0', 'id': id, 'result': {}}
    if method == 'tools/list': return {'jsonrpc': '2.0', 'id': id, 'result': {'tools': _listed()}}
    if method == 'tools/call':
        tool, args = BY_NAME.get(params.get('name')), params.get('arguments') or {}
        if not tool: return _error(id, -32602, f"unknown tool: {params.get('name')}")
        if not isinstance(args, dict): return _error(id, -32602, 'arguments: an object')
        try: result = tool[3](data, person, args)
        except Failed as e: return {'jsonrpc': '2.0', 'id': id, 'result': {'content': [{'type': 'text', 'text': str(e)}], 'isError': True}}
        return {'jsonrpc': '2.0', 'id': id, 'result': {'content': [{'type': 'text', 'text': json.dumps(result, ensure_ascii=False)}], 'structuredContent': result}}
    return _error(id, -32601, f'no such method: {method}')

def person_of(data, user):
    """The reader whose Home Assistant user, or proxy login, that is."""
    return next((p['id'] for p in marks.people(data) if p['user'] and p['user'] == user), None) if isinstance(user, str) and re.fullmatch(r'[^\x00-\x1f]{1,200}', user) else None
