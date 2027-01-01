"""The household's printed books: found on Hardcover, and kept here, as Amazon does not know them.

A printed book is in the table `physical`, by Hardcover's id: {t, au, s: series, sid: Hardcover's series, p: its place, slug, img, d: added}.
On the pages it is a book like the others, with the ASIN `hc-<id>`; series.py puts it into the series of that name, or
makes one. How many books that series has, and when the next comes out, is asked of Hardcover (enrich.behind).

The web process has no Hardcover token, so a search goes through app.py: the page asks (marks.LOOKUP), the `lookup`
job answers in the document `physical_found`, and the page reads it there.
"""
import datetime, json, re
from . import db, hardcover, marks, synopsis

PREFIX = 'hc-'
MOST = 10   # books a search shows
WHAT = re.compile(r'^[^\x00-\x1f]{1,200}\Z')

def asin(id): return f'{PREFIX}{id}'
def is_printed(a): return isinstance(a, str) and a.startswith(PREFIX)

def books(data):
    """{id: book} of what the household has in print."""
    return db.table(data, 'physical')

def _series(book):
    """(name, Hardcover id, place) of the series the book is first in, or Nones."""
    rows = sorted((r for r in book.get('book_series') or [] if r.get('series') and r.get('position') is not None), key=lambda r: not r.get('featured'))
    return (rows[0]['series']['name'], rows[0]['series']['id'], rows[0]['position']) if rows else (None, None, None)

def found(book):
    """A Hardcover book as the page shows it, and as it is kept once it is added."""
    name, sid, at = _series(book)
    img = (book.get('image') or {}).get('url') or ''
    authors = [c['author']['name'] for c in book.get('contributions') or [] if (c.get('author') or {}).get('name') and not c.get('contribution')]
    return {'id': book['id'], 't': book.get('title') or '', 'au': ', '.join(authors[:2]), 's': name, 'sid': sid, 'p': at, 'slug': book.get('slug') or '',
            'img': img if img.startswith('https://assets.hardcover.app/') else None, 'year': (book.get('release_date') or '')[:4] or None,
            'sy': synopsis.shorten(synopsis.clean(book.get('description'))) or None}

def search(words):
    """Hardcover's books for these words, the most read first."""
    ids = hardcover.ask('query Find($q: String!) { search(query: $q, query_type: "Book", per_page: %d) { ids } }' % MOST, {'q': words})['search'].get('ids') or []
    known = hardcover.by_id([int(i) for i in ids])
    return [found(known[int(i)]) for i in ids if int(i) in known and not known[int(i)].get('compilation')]

# --- asked by the pages (web.py) ---
def ask_search(data, words):
    if not isinstance(words, str) or not WHAT.match(words.strip()): raise ValueError('find: the words to look for')
    marks.ask(data, marks.LOOKUP, q=words.strip())

def shown(data):
    """What the page needs: the printed books, and the answer to the last search."""
    return {'books': sorted(books(data).values(), key=lambda b: (b.get('s') or b['t']).lower()), 'found': db.read(data, 'physical_found') or {},
            'asked': json.loads(marks.asked(data, marks.LOOKUP) or '{}').get('at')}

def add(data, id, person=None):
    """One of the books the last search found. person: on whose shelf it goes, unless it joins a series somebody reads."""
    book = next((b for b in (db.read(data, 'physical_found') or {}).get('books') or [] if b['id'] == id), None)
    if type(id) is not int or not book: raise ValueError('add: a book the last search found')
    today = datetime.date.today().isoformat()
    db.put(data, 'physical', {str(id): {k: v for k, v in {**book, 'd': today}.items() if k not in ('year', 'sy')}})
    if book.get('sy'): db.put(data, 'synopses', {asin(id): {'text': book['sy'], 'at': today}})
    if person:
        key = f"hcs-{book['sid']}" if book['sid'] else asin(id)
        if not marks.readers(data).get(key): marks.change(data, person, {key: {marks.BY + person: True}}, themselves=True)
    marks.ask(data, marks.LOOKUP, behind=True)   # how long its series is, and then the pages again
    return shown(data)

def remove(data, id):
    if type(id) is not int or str(id) not in books(data): raise ValueError('remove: a printed book')
    db.drop(data, 'physical', [str(id)]); marks.ask(data, marks.REBUILD)
    return shown(data)

# --- the job ---
def lookup(data, log=print):
    """Whatever the page asked for last: a search, or to know the series of the books just added."""
    from . import enrich, pages
    wanted = json.loads(marks.asked(data, marks.LOOKUP) or '{}')
    if not hardcover.sign_in(data):
        db.write(data, 'physical_found', {'at': wanted.get('at'), 'q': wanted.get('q'), 'error': 'Searching needs a Hardcover token, in the configuration of the app.'}); return
    if wanted.get('q'):
        try: doc = {'books': search(wanted['q'])}
        except (hardcover.Refused, OSError, KeyError) as e: log('hardcover: the search failed:', e); doc = {'error': 'Hardcover did not answer. Try again in a minute.'}
        db.write(data, 'physical_found', {'at': wanted['at'], 'q': wanted['q'], **doc})
    if wanted.get('behind'):
        pages.rebuild(data)   # so the series of the new book is there to be looked up
        try: enrich.behind(data, log=log, only_printed=True)
        except (hardcover.Refused, OSError) as e: log('hardcover: the series of the printed books were not looked up:', e)
        pages.rebuild(data)
